import random
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Any, Optional
import json
import math

class GeneticAlgorithmScheduler:
    def __init__(self, population_size=100, generations=200, mutation_rate=0.1, 
                 crossover_rate=0.8, elitism_count=2):
        self.population_size = population_size
        self.generations = generations
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate
        self.elitism_count = elitism_count
        
        # Time slots (7am-7pm, 2-hour slots)
        self.time_slots = ['07:00-09:00', '09:00-11:00', '11:00-13:00', 
                          '13:00-15:00', '15:00-17:00', '17:00-19:00']
        self.days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']
        self.weeks = list(range(1, 15))  # 14 weeks semester
        self.cat_weeks = [6, 7, 9, 10]   # CAT weeks (avoid regular classes)
        self.exam_weeks = [13, 14]       # Exam weeks
        
        # Fitness threshold to stop early (95% of base)
        self.fitness_threshold = 9500
        
    def create_individual(self, units: List[Dict], lecturers: List[Dict], 
                         venues: List[Dict], constraints: Dict) -> List[Dict]:
        """Create a random timetable individual"""
        individual = []
        unit_assignments = {}
        
        # Shuffle units to avoid ordering bias
        shuffled_units = list(units)
        random.shuffle(shuffled_units)
        
        for unit in shuffled_units:
            weekly_slots = math.ceil(unit.get('weekly_hours', 3) / 2)
            slots_scheduled = 0
            max_attempts = 100  # increase attempts per unit
            
            # Get available lecturers for this unit
            unit_lecturers = [l for l in lecturers 
                            if unit['unit_id'] in l.get('teachable_units', [])]
            if not unit_lecturers:
                # No lecturer assigned to this unit – skip it
                print(f"Warning: Unit {unit.get('code')} has no qualified lecturers. Skipping.")
                continue
            
            for attempt in range(max_attempts):
                if slots_scheduled >= weekly_slots:
                    break
                
                # Pick a week (avoid CAT/exam weeks)
                available_weeks = [w for w in self.weeks 
                                 if w not in self.cat_weeks + self.exam_weeks]
                if not available_weeks:
                    break
                week = random.choice(available_weeks)
                
                lecturer = random.choice(unit_lecturers)
                
                # Get available venues based on capacity
                suitable_venues = [v for v in venues 
                                 if v.get('capacity', 0) >= unit.get('expected_students', 30)]
                if not suitable_venues:
                    break
                venue = random.choice(suitable_venues)
                
                # Random day and time slot
                day = random.choice(self.days)
                time_slot = random.choice(self.time_slots)
                
                # Check lecturer availability
                if not self.check_lecturer_availability(lecturer, day, time_slot, week):
                    available_times = self.get_available_times(lecturer, day, week)
                    if available_times:
                        time_slot = random.choice(available_times)
                    else:
                        continue
                
                # Check lecturer weekly hours
                lecturer_key = f"{lecturer.get('lecturer_id', '')}_{week}"
                current_hours = unit_assignments.get(lecturer_key, {}).get('hours', 0)
                if current_hours + 2 > lecturer.get('max_weekly_hours', 20):
                    continue
                
                slot = {
                    'unit_id': unit.get('unit_id', ''),
                    'unit_code': unit.get('code', ''),
                    'unit_name': unit.get('name', ''),
                    'lecturer_id': lecturer.get('lecturer_id', ''),
                    'lecturer_name': lecturer.get('name', ''),
                    'venue_id': venue.get('venue_id', ''),
                    'venue_name': venue.get('name', ''),
                    'day': day,
                    'time_slot': time_slot,
                    'week': week,
                    'duration_hours': 2,
                    'expected_students': unit.get('expected_students', 30)
                }
                
                individual.append(slot)
                slots_scheduled += 1
                
                # Update lecturer assignments
                if lecturer_key not in unit_assignments:
                    unit_assignments[lecturer_key] = {'hours': 0, 'slots': []}
                unit_assignments[lecturer_key]['hours'] += 2
                unit_assignments[lecturer_key]['slots'].append(slot)
        
        return individual
    
    def check_lecturer_availability(self, lecturer: Dict, day: str, 
                                   time_slot: str, week: int) -> bool:
        """Check if lecturer is available at given time"""
        availability = lecturer.get('availability_matrix', {})
        if not availability:
            return True
            
        day_availability = availability.get(day, {})
        unavailable = day_availability.get('unavailable', [])
        if time_slot in unavailable:
            return False
        
        week_unavailable = availability.get('week_unavailable', [])
        if week in week_unavailable:
            return False
            
        return True
    
    def get_available_times(self, lecturer: Dict, day: str, week: int) -> List[str]:
        """Get available time slots for lecturer on given day and week"""
        availability = lecturer.get('availability_matrix', {})
        if not availability:
            return self.time_slots.copy()
            
        day_availability = availability.get(day, {})
        available_times = self.time_slots.copy()
        unavailable = day_availability.get('unavailable', [])
        available_times = [t for t in available_times if t not in unavailable]
        
        week_unavailable = availability.get('week_unavailable', [])
        if week in week_unavailable:
            return []
            
        return available_times
    
    def calculate_fitness(self, individual: List[Dict], constraints: Dict) -> float:
        """Calculate fitness score for an individual (higher is better)"""
        # Base score (high to allow penalties)
        fitness = 10000.0
        penalties = 0.0
        
        # Track bookings
        venue_bookings = {}
        lecturer_bookings = {}
        unit_weekly_slots = {}
        lecturer_weekly_hours = {}
        lecturer_daily_slots = {}
        
        for slot in individual:
            # 1. Venue double booking (heaviest penalty)
            venue_key = (slot.get('venue_id'), slot.get('day'), slot.get('time_slot'), slot.get('week'))
            if venue_key in venue_bookings:
                penalties += 200.0
            else:
                venue_bookings[venue_key] = True
            
            # 2. Lecturer double booking
            lecturer_key = (slot.get('lecturer_id'), slot.get('day'), slot.get('time_slot'), slot.get('week'))
            if lecturer_key in lecturer_bookings:
                penalties += 300.0  # Higher penalty for lecturer conflict
            else:
                lecturer_bookings[lecturer_key] = True
            
            # 3. Lecturer availability
            lecturer = next((l for l in constraints.get('lecturers', []) 
                           if l.get('lecturer_id') == slot.get('lecturer_id')), None)
            if lecturer and not self.check_lecturer_availability(lecturer, 
                                                               slot.get('day', ''), 
                                                               slot.get('time_slot', ''), 
                                                               slot.get('week', 1)):
                penalties += 100.0
            
            # 4. Venue capacity
            unit = next((u for u in constraints.get('units', []) 
                        if u.get('unit_id') == slot.get('unit_id')), None)
            venue = next((v for v in constraints.get('venues', []) 
                         if v.get('venue_id') == slot.get('venue_id')), None)
            if unit and venue and venue.get('capacity', 0) < unit.get('expected_students', 0):
                capacity_diff = unit.get('expected_students', 0) - venue.get('capacity', 0)
                penalties += float(capacity_diff) * 10.0  # Penalty based on capacity difference
            
            # 5. Track unit weekly hours
            unit_week_key = (slot.get('unit_id'), slot.get('week'))
            unit_weekly_slots[unit_week_key] = unit_weekly_slots.get(unit_week_key, 0) + slot.get('duration_hours', 2)
            
            # 6. Track lecturer weekly hours
            lwk_key = (slot.get('lecturer_id'), slot.get('week'))
            lecturer_weekly_hours[lwk_key] = lecturer_weekly_hours.get(lwk_key, 0) + slot.get('duration_hours', 2)
            
            # 7. Track lecturer daily slots
            ld_key = (slot.get('lecturer_id'), slot.get('day'))
            lecturer_daily_slots[ld_key] = lecturer_daily_slots.get(ld_key, 0) + 1
        
        # 8. Penalize lecturers exceeding max weekly hours
        for (lecturer_id, week), hours in lecturer_weekly_hours.items():
            lecturer = next((l for l in constraints.get('lecturers', []) 
                           if l.get('lecturer_id') == lecturer_id), None)
            if lecturer:
                max_hours = lecturer.get('max_weekly_hours', 20)
                if hours > max_hours:
                    overtime = hours - max_hours
                    penalties += float(overtime) * 20.0
        
        # 9. Penalize missing unit hours
        for unit in constraints.get('units', []):
            required_hours = unit.get('weekly_hours', 3)
            for week in self.weeks:
                if week not in self.cat_weeks + self.exam_weeks:
                    key = (unit.get('unit_id'), week)
                    actual_hours = unit_weekly_slots.get(key, 0)
                    if actual_hours < required_hours:
                        penalties += (required_hours - actual_hours) * 15.0  # Heavy penalty for missing hours
        
        # 10. Penalize too many slots on one day
        for (lecturer_id, day), slot_count in lecturer_daily_slots.items():
            if slot_count > 3:
                penalties += (slot_count - 3) * 10.0
        
        # 11. Penalize classes in CAT/exam weeks (if not CAT/exam)
        for slot in individual:
            if slot.get('week') in self.cat_weeks + self.exam_weeks:
                unit = next((u for u in constraints.get('units', []) 
                           if u.get('unit_id') == slot.get('unit_id')), None)
                if unit and not (unit.get('is_cat', False) or unit.get('is_exam', False)):
                    penalties += 80.0
        
        # Bonuses for good patterns (reduce penalty, not add to fitness directly)
        bonuses = 0.0
        
        # Bonus for good venue utilization (if many slots scheduled)
        total_slots = len(individual)
        if total_slots > 0:
            venue_count = len(constraints.get('venues', []))
            unique_venues = len(set(slot.get('venue_id') for slot in individual))
            if venue_count > 0 and unique_venues / venue_count > 0.6:
                bonuses += 50.0
        
        # Bonus for balanced lecturer workload
        if self.is_workload_balanced(lecturer_weekly_hours, constraints):
            bonuses += 30.0
        
        fitness = fitness - penalties + bonuses
        return max(fitness, 0.1)  # Ensure positive
    
    def group_by_student(self, individual: List[Dict], constraints: Dict) -> Dict:
        """Group slots by student (simplified simulation)"""
        student_schedules = {}
        for unit in constraints.get('units', []):
            unit_slots = [s for s in individual if s.get('unit_id') == unit.get('unit_id')]
            if unit_slots:
                student_count = min(30, unit.get('expected_students', 30))
                for i in range(student_count):
                    student_id = f"student_{unit.get('unit_id')}_{i}"
                    if student_id not in student_schedules:
                        student_schedules[student_id] = []
                    student_schedules[student_id].extend(unit_slots)
        return student_schedules
    
    def has_good_schedule_pattern(self, student_slots: List[Dict]) -> bool:
        if len(student_slots) < 2:
            return False
        slots_by_day = {}
        for slot in student_slots:
            day = slot.get('day', '')
            slots_by_day.setdefault(day, []).append(slot)
        for day, slots in slots_by_day.items():
            if len(slots) >= 2:
                time_indices = []
                for s in slots:
                    try:
                        idx = self.time_slots.index(s.get('time_slot', ''))
                        time_indices.append(idx)
                    except ValueError:
                        continue
                time_indices.sort()
                for i in range(len(time_indices) - 1):
                    if time_indices[i+1] - time_indices[i] == 1:
                        return True
        return False
    
    def is_workload_balanced(self, lecturer_hours: Dict, constraints: Dict) -> bool:
        if not lecturer_hours:
            return True
        utilizations = []
        for (lecturer_id, week), hours in lecturer_hours.items():
            lecturer = next((l for l in constraints.get('lecturers', []) 
                           if l.get('lecturer_id') == lecturer_id), None)
            if lecturer:
                max_hours = lecturer.get('max_weekly_hours', 20)
                if max_hours > 0:
                    utilizations.append(hours / max_hours)
        if not utilizations:
            return True
        variance = float(np.var(utilizations)) if utilizations else 0
        return variance < 0.05
    
    def tournament_selection(self, population: List[List[Dict]], 
                           fitness_scores: List[float], tournament_size: int = 3) -> List[Dict]:
        if not population or not fitness_scores:
            return []
        tournament_indices = random.sample(range(len(population)), min(tournament_size, len(population)))
        tournament_fitness = [fitness_scores[i] for i in tournament_indices]
        winner_idx = tournament_indices[tournament_fitness.index(max(tournament_fitness))]
        return population[winner_idx]
    
    def crossover(self, parent1: List[Dict], parent2: List[Dict], 
                 units: List[Dict], lecturers: List[Dict], venues: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
        if random.random() > self.crossover_rate or not parent1 or not parent2:
            return parent1[:], parent2[:]
        min_len = min(len(parent1), len(parent2))
        if min_len < 2:
            return parent1[:], parent2[:]
        crossover_point = random.randint(1, min_len - 1)
        child1 = parent1[:crossover_point] + parent2[crossover_point:]
        child2 = parent2[:crossover_point] + parent1[crossover_point:]
        child1 = self.repair_individual(child1, units, lecturers, venues)
        child2 = self.repair_individual(child2, units, lecturers, venues)
        return child1, child2
    
    def mutate(self, individual: List[Dict], units: List[Dict], 
              lecturers: List[Dict], venues: List[Dict]) -> List[Dict]:
        if random.random() > self.mutation_rate or not individual:
            return individual[:]
        mutated = individual[:]
        mutation_type = random.choice([
            'change_time', 'change_venue', 'change_lecturer', 
            'swap_slots', 'add_slot', 'remove_slot'
        ])
        if mutation_type == 'change_time' and mutated:
            idx = random.randint(0, len(mutated)-1)
            mutated[idx]['day'] = random.choice(self.days)
            mutated[idx]['time_slot'] = random.choice(self.time_slots)
        elif mutation_type == 'change_venue' and mutated:
            idx = random.randint(0, len(mutated)-1)
            slot = mutated[idx]
            suitable_venues = [v for v in venues 
                             if v.get('capacity',0) >= slot.get('expected_students',30)]
            if suitable_venues:
                new_venue = random.choice(suitable_venues)
                mutated[idx]['venue_id'] = new_venue.get('venue_id','')
                mutated[idx]['venue_name'] = new_venue.get('name','')
        elif mutation_type == 'change_lecturer' and mutated:
            idx = random.randint(0, len(mutated)-1)
            slot = mutated[idx]
            unit_lecturers = [l for l in lecturers 
                            if slot.get('unit_id') in l.get('teachable_units', [])]
            if unit_lecturers:
                new_lecturer = random.choice(unit_lecturers)
                mutated[idx]['lecturer_id'] = new_lecturer.get('lecturer_id','')
                mutated[idx]['lecturer_name'] = new_lecturer.get('name','')
        elif mutation_type == 'swap_slots' and len(mutated) >= 2:
            i1, i2 = random.sample(range(len(mutated)), 2)
            mutated[i1], mutated[i2] = mutated[i2], mutated[i1]
        elif mutation_type == 'add_slot':
            if units:
                unit = random.choice(units)
                weekly_slots = math.ceil(unit.get('weekly_hours',3)/2)
                current_slots = [s for s in mutated if s.get('unit_id') == unit.get('unit_id')]
                if len(current_slots) < weekly_slots:
                    new_slot = self.create_slot(unit, lecturers, venues)
                    if new_slot:
                        mutated.append(new_slot)
        elif mutation_type == 'remove_slot' and mutated:
            remove_idx = random.randint(0, len(mutated)-1)
            mutated.pop(remove_idx)
        return mutated
    
    def create_slot(self, unit: Dict, lecturers: List[Dict], venues: List[Dict]) -> Optional[Dict]:
        unit_lecturers = [l for l in lecturers 
                         if unit.get('unit_id') in l.get('teachable_units', [])]
        if not unit_lecturers:
            return None
        lecturer = random.choice(unit_lecturers)
        suitable_venues = [v for v in venues 
                         if v.get('capacity',0) >= unit.get('expected_students',30)]
        if not suitable_venues:
            return None
        venue = random.choice(suitable_venues)
        available_weeks = [w for w in self.weeks 
                         if w not in self.cat_weeks + self.exam_weeks]
        if not available_weeks:
            return None
        week = random.choice(available_weeks)
        day = random.choice(self.days)
        time_slot = random.choice(self.time_slots)
        if not self.check_lecturer_availability(lecturer, day, time_slot, week):
            available_times = self.get_available_times(lecturer, day, week)
            if not available_times:
                return None
            time_slot = random.choice(available_times)
        return {
            'unit_id': unit.get('unit_id', ''),
            'unit_code': unit.get('code', ''),
            'unit_name': unit.get('name', ''),
            'lecturer_id': lecturer.get('lecturer_id', ''),
            'lecturer_name': lecturer.get('name', ''),
            'venue_id': venue.get('venue_id', ''),
            'venue_name': venue.get('name', ''),
            'day': day,
            'time_slot': time_slot,
            'week': week,
            'duration_hours': 2,
            'expected_students': unit.get('expected_students', 30)
        }
    
    def repair_individual(self, individual: List[Dict], units: List[Dict], 
                         lecturers: List[Dict], venues: List[Dict]) -> List[Dict]:
        repaired = []
        venue_bookings = set()
        lecturer_bookings = set()
        for slot in individual:
            vkey = (slot.get('venue_id'), slot.get('day'), slot.get('time_slot'), slot.get('week'))
            lkey = (slot.get('lecturer_id'), slot.get('day'), slot.get('time_slot'), slot.get('week'))
            if vkey in venue_bookings or lkey in lecturer_bookings:
                fixed = self.fix_slot_conflict(slot, venue_bookings, lecturer_bookings, units, lecturers, venues)
                if fixed:
                    repaired.append(fixed)
                    venue_bookings.add((fixed.get('venue_id'), fixed.get('day'), fixed.get('time_slot'), fixed.get('week')))
                    lecturer_bookings.add((fixed.get('lecturer_id'), fixed.get('day'), fixed.get('time_slot'), fixed.get('week')))
            else:
                repaired.append(slot)
                venue_bookings.add(vkey)
                lecturer_bookings.add(lkey)
        return repaired
    
    def fix_slot_conflict(self, slot: Dict, venue_bookings: set, lecturer_bookings: set,
                         units: List[Dict], lecturers: List[Dict], venues: List[Dict]) -> Optional[Dict]:
        # Try different time slots
        for day in self.days:
            for time_slot in self.time_slots:
                available_weeks = [slot.get('week',1)] + [w for w in self.weeks if w not in self.cat_weeks+self.exam_weeks]
                for week in available_weeks:
                    vkey = (slot.get('venue_id'), day, time_slot, week)
                    lkey = (slot.get('lecturer_id'), day, time_slot, week)
                    if vkey not in venue_bookings and lkey not in lecturer_bookings:
                        lecturer = next((l for l in lecturers if l.get('lecturer_id') == slot.get('lecturer_id')), None)
                        if lecturer and self.check_lecturer_availability(lecturer, day, time_slot, week):
                            fixed = slot.copy()
                            fixed['day'] = day
                            fixed['time_slot'] = time_slot
                            fixed['week'] = week
                            return fixed
        # Try different venue
        unit = next((u for u in units if u.get('unit_id') == slot.get('unit_id')), None)
        if unit:
            suitable_venues = [v for v in venues if v.get('capacity',0) >= unit.get('expected_students',30)]
            for venue in suitable_venues:
                vkey = (venue.get('venue_id'), slot.get('day'), slot.get('time_slot'), slot.get('week'))
                if vkey not in venue_bookings:
                    fixed = slot.copy()
                    fixed['venue_id'] = venue.get('venue_id','')
                    fixed['venue_name'] = venue.get('name','')
                    return fixed
        return None
    
    def run(self, units: List[Dict], lecturers: List[Dict], 
           venues: List[Dict], constraints: Dict) -> Tuple[List[Dict], float]:
        """Run the genetic algorithm to generate optimal timetable"""
        population = []
        print(f"Initializing population of size {self.population_size}...")
        for i in range(self.population_size):
            ind = self.create_individual(units, lecturers, venues, constraints)
            population.append(ind)
            if (i+1) % 20 == 0:
                print(f"  Created {i+1}/{self.population_size} individuals")
        
        best_individual = None
        best_fitness = 0.0
        no_improvement_count = 0
        print(f"Running {self.generations} generations...")
        
        for generation in range(self.generations):
            # Evaluate fitness
            fitness_scores = [self.calculate_fitness(ind, constraints) for ind in population]
            max_fitness = max(fitness_scores)
            avg_fitness = sum(fitness_scores) / len(fitness_scores)
            if max_fitness > best_fitness:
                best_fitness = max_fitness
                best_idx = fitness_scores.index(max_fitness)
                best_individual = population[best_idx][:]
                print(f"  Generation {generation+1}: New best fitness = {best_fitness:.2f}")
                no_improvement_count = 0
            else:
                no_improvement_count += 1
            
            if generation % 50 == 0:
                print(f"  Generation {generation+1}: Best = {best_fitness:.2f}, Avg = {avg_fitness:.2f}")
            
            # Early termination if good enough
            if best_fitness >= self.fitness_threshold:
                print(f"  Early stop at generation {generation+1}: fitness {best_fitness:.2f} >= {self.fitness_threshold}")
                break
            
            # Selection (elitism + tournament)
            new_population = []
            elite_indices = sorted(range(len(fitness_scores)), key=lambda i: fitness_scores[i], reverse=True)[:self.elitism_count]
            for idx in elite_indices:
                new_population.append(population[idx][:])
            
            while len(new_population) < self.population_size:
                p1 = self.tournament_selection(population, fitness_scores)
                p2 = self.tournament_selection(population, fitness_scores)
                c1, c2 = self.crossover(p1, p2, units, lecturers, venues)
                c1 = self.mutate(c1, units, lecturers, venues)
                c2 = self.mutate(c2, units, lecturers, venues)
                new_population.extend([c1, c2])
            
            population = new_population[:self.population_size]
        
        print(f"Completed {generation+1} generations. Best fitness = {best_fitness:.2f}")
        if best_individual:
            best_individual = self.repair_individual(best_individual, units, lecturers, venues)
            best_fitness = self.calculate_fitness(best_individual, constraints)
            print(f"Final repaired fitness = {best_fitness:.2f}")
        else:
            best_individual = []
        return best_individual, best_fitness