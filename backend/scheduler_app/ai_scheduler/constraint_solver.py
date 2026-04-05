from typing import List, Dict, Set, Tuple, Any
from datetime import datetime, timedelta

class ConstraintSolver:
    def __init__(self):
        self.constraints = {}
        self.conflict_cache = {}
        
    def add_constraint(self, constraint_type: str, **kwargs):
        """Add scheduling constraint"""
        if constraint_type not in self.constraints:
            self.constraints[constraint_type] = []
        self.constraints[constraint_type].append(kwargs)
    
    def check_hard_constraints(self, slot: Dict, existing_slots: List[Dict]) -> Tuple[bool, List[str]]:
        """Check hard constraints that cannot be violated"""
        violations = []
        
        # 1. Venue double booking
        if self.check_venue_conflict(slot, existing_slots):
            violations.append('venue_conflict')
        
        # 2. Lecturer double booking
        if self.check_lecturer_conflict(slot, existing_slots):
            violations.append('lecturer_conflict')
        
        # 3. Venue capacity
        if not self.check_venue_capacity(slot):
            violations.append('venue_capacity')
        
        # 4. Lecturer availability
        if not self.check_lecturer_availability(slot):
            violations.append('lecturer_unavailable')
        
        # 5. Time slot validity
        if not self.check_time_slot_validity(slot):
            violations.append('invalid_time')
        
        return len(violations) == 0, violations
    
    def check_soft_constraints(self, slot: Dict, existing_slots: List[Dict]) -> Dict[str, float]:
        """Check soft constraints with penalty scores"""
        penalties = {}
        
        # 1. Lecturer workload balance
        workload_penalty = self.calculate_workload_penalty(slot, existing_slots)
        if workload_penalty > 0:
            penalties['lecturer_overload'] = workload_penalty
        
        # 2. Student schedule gaps
        gap_penalty = self.calculate_schedule_gap_penalty(slot, existing_slots)
        if gap_penalty > 0:
            penalties['schedule_gap'] = gap_penalty
        
        # 3. Venue preference
        venue_pref_penalty = self.calculate_venue_preference_penalty(slot)
        if venue_pref_penalty > 0:
            penalties['venue_preference'] = venue_pref_penalty
        
        # 4. Time preference
        time_pref_penalty = self.calculate_time_preference_penalty(slot)
        if time_pref_penalty > 0:
            penalties['time_preference'] = time_pref_penalty
        
        return penalties
    
    def check_venue_conflict(self, slot: Dict, existing_slots: List[Dict]) -> bool:
        """Check if venue is already booked"""
        for existing in existing_slots:
            if (existing['venue_id'] == slot['venue_id'] and
                existing['day'] == slot['day'] and
                existing['time_slot'] == slot['time_slot'] and
                existing['week'] == slot['week']):
                return True
        return False
    
    def check_lecturer_conflict(self, slot: Dict, existing_slots: List[Dict]) -> bool:
        """Check if lecturer is already booked"""
        for existing in existing_slots:
            if (existing['lecturer_id'] == slot['lecturer_id'] and
                existing['day'] == slot['day'] and
                existing['time_slot'] == slot['time_slot'] and
                existing['week'] == slot['week']):
                return True
        return False
    
    def check_venue_capacity(self, slot: Dict) -> bool:
        """Check if venue has sufficient capacity"""
        # This needs venue and unit data from database
        # For now, assume it's checked elsewhere
        return True
    
    def check_lecturer_availability(self, slot: Dict) -> bool:
        """Check if lecturer is available at this time"""
        # This needs lecturer availability data
        # For now, assume it's checked elsewhere
        return True
    
    def check_time_slot_validity(self, slot: Dict) -> bool:
        """Check if time slot is valid"""
        valid_days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']
        valid_time_slots = ['07:00-09:00', '09:00-11:00', '11:00-13:00',
                          '13:00-15:00', '15:00-17:00', '17:00-19:00']
        
        return (slot['day'] in valid_days and 
                slot['time_slot'] in valid_time_slots and
                1 <= slot['week'] <= 14)
    
    def calculate_workload_penalty(self, slot: Dict, existing_slots: List[Dict]) -> float:
        """Calculate penalty for lecturer workload imbalance"""
        # Count lecturer's slots this week
        lecturer_slots = [s for s in existing_slots 
                         if s['lecturer_id'] == slot['lecturer_id'] 
                         and s['week'] == slot['week']]
        
        total_hours = sum(s.get('duration_hours', 2) for s in lecturer_slots)
        
        # Assume max weekly hours is 20
        max_hours = 20
        if total_hours > max_hours:
            return (total_hours - max_hours) * 5.0  # Penalty per overtime hour
        
        return 0.0
    
    def calculate_schedule_gap_penalty(self, slot: Dict, existing_slots: List[Dict]) -> float:
        """Calculate penalty for poor schedule gaps"""
        # This is simplified - would need student enrollment data
        # For now, check if slot creates large gaps in venue usage
        
        # Get other slots in same venue on same day
        venue_slots = [s for s in existing_slots 
                      if s['venue_id'] == slot['venue_id'] 
                      and s['day'] == slot['day']
                      and s['week'] == slot['week']]
        
        if not venue_slots:
            return 0.0
        
        # Sort by time
        time_order = ['07:00-09:00', '09:00-11:00', '11:00-13:00',
                     '13:00-15:00', '15:00-17:00', '17:00-19:00']
        
        venue_times = [s['time_slot'] for s in venue_slots]
        all_times = venue_times + [slot['time_slot']]
        all_times.sort(key=lambda x: time_order.index(x))
        
        # Calculate gaps
        total_gap = 0
        for i in range(len(all_times) - 1):
            idx1 = time_order.index(all_times[i])
            idx2 = time_order.index(all_times[i + 1])
            gap = idx2 - idx1 - 1  # Number of empty slots between
            total_gap += max(0, gap)
        
        return total_gap * 2.0  # Penalty per gap slot
    
    def calculate_venue_preference_penalty(self, slot: Dict) -> float:
        """Calculate penalty for non-preferred venues"""
        # This would use venue preference data
        # For now, return 0
        return 0.0
    
    def calculate_time_preference_penalty(self, slot: Dict) -> float:
        """Calculate penalty for non-preferred times"""
        # This would use time preference data
        # Morning slots (07:00-11:00) are preferred
        morning_slots = ['07:00-09:00', '09:00-11:00']
        
        if slot['time_slot'] in morning_slots:
            return -5.0  # Bonus for morning slots
        elif slot['time_slot'] in ['17:00-19:00']:
            return 3.0  # Penalty for evening slots
        
        return 0.0
    
    def resolve_venue_conflict(self, conflicting_slot: Dict, venues: List[Dict], 
                              existing_slots: List[Dict], week: int) -> Tuple[bool, Dict]:
        """Find alternative venue for conflicting slot"""
        day = conflicting_slot['day']
        time_slot = conflicting_slot['time_slot']
        required_capacity = conflicting_slot.get('required_capacity', 30)
        
        # Sort venues by suitability
        suitable_venues = []
        for venue in venues:
            if venue['capacity'] >= required_capacity:
                # Check if venue is free
                venue_free = True
                for existing in existing_slots:
                    if (existing['venue_id'] == venue['venue_id'] and
                        existing['day'] == day and
                        existing['time_slot'] == time_slot and
                        existing['week'] == week):
                        venue_free = False
                        break
                
                if venue_free:
                    # Calculate suitability score
                    score = self.calculate_venue_suitability(venue, conflicting_slot)
                    suitable_venues.append((score, venue))
        
        if suitable_venues:
            # Get best venue
            suitable_venues.sort(reverse=True)
            best_venue = suitable_venues[0][1]
            
            resolved_slot = conflicting_slot.copy()
            resolved_slot['venue_id'] = best_venue['venue_id']
            resolved_slot['venue_name'] = best_venue['name']
            
            return True, resolved_slot
        
        return False, conflicting_slot
    
    def calculate_venue_suitability(self, venue: Dict, slot: Dict) -> float:
        """Calculate how suitable a venue is for a slot"""
        score = 100.0
        
        # Capacity utilization
        capacity_utilization = slot.get('expected_students', 30) / venue['capacity']
        if capacity_utilization > 0.8:
            score += 20  # Bonus for good utilization
        elif capacity_utilization < 0.3:
            score -= 10  # Penalty for underutilization
        
        # Venue type matching
        if venue.get('venue_type') == 'lecture_hall':
            score += 10
        elif venue.get('venue_type') == 'lab' and slot.get('requires_lab', False):
            score += 30
        
        # Location preference
        # Could add penalties for distance from department, etc.
        
        return score
    
    def resolve_lecturer_conflict(self, conflicting_slot: Dict, lecturers: List[Dict],
                                 existing_slots: List[Dict]) -> Tuple[bool, Dict]:
        """Find alternative lecturer for conflicting slot"""
        unit_id = conflicting_slot['unit_id']
        day = conflicting_slot['day']
        time_slot = conflicting_slot['time_slot']
        week = conflicting_slot['week']
        
        # Find lecturers qualified to teach this unit
        qualified_lecturers = []
        for lecturer in lecturers:
            # Check if lecturer can teach this unit
            # This would need unit-lecturer qualification data
            # For now, assume all lecturers are qualified
            
            # Check if lecturer is available
            lecturer_available = True
            for existing in existing_slots:
                if (existing['lecturer_id'] == lecturer['lecturer_id'] and
                    existing['day'] == day and
                    existing['time_slot'] == time_slot and
                    existing['week'] == week):
                    lecturer_available = False
                    break
            
            if lecturer_available:
                # Calculate suitability
                score = self.calculate_lecturer_suitability(lecturer, conflicting_slot)
                qualified_lecturers.append((score, lecturer))
        
        if qualified_lecturers:
            # Get best lecturer
            qualified_lecturers.sort(reverse=True)
            best_lecturer = qualified_lecturers[0][1]
            
            resolved_slot = conflicting_slot.copy()
            resolved_slot['lecturer_id'] = best_lecturer['lecturer_id']
            resolved_slot['lecturer_name'] = best_lecturer['name']
            
            return True, resolved_slot
        
        return False, conflicting_slot
    
    def calculate_lecturer_suitability(self, lecturer: Dict, slot: Dict) -> float:
        """Calculate how suitable a lecturer is for a slot"""
        score = 100.0
        
        # Workload consideration
        current_hours = lecturer.get('current_hours', 0)
        max_hours = lecturer.get('max_weekly_hours', 20)
        
        if current_hours + 2 > max_hours:
            score -= 50  # Heavy penalty for overload
        elif current_hours < max_hours * 0.5:
            score += 20  # Bonus for underutilized lecturers
        
        # Preference score (from LecturerUnit model)
        preference = lecturer.get('preference_score', 5)
        score += (preference - 5) * 5  # Scale preference score
        
        return score
    
    def resolve_time_conflict(self, conflicting_slot: Dict, existing_slots: List[Dict],
                             week: int) -> Tuple[bool, Dict]:
        """Find alternative time for conflicting slot"""
        days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']
        time_slots = ['07:00-09:00', '09:00-11:00', '11:00-13:00',
                     '13:00-15:00', '15:00-17:00', '17:00-19:00']
        
        # Try different time slots
        for day in days:
            for time_slot in time_slots:
                # Check for conflicts
                has_conflict = False
                
                # Check venue conflict
                for existing in existing_slots:
                    if (existing['venue_id'] == conflicting_slot['venue_id'] and
                        existing['day'] == day and
                        existing['time_slot'] == time_slot and
                        existing['week'] == week):
                        has_conflict = True
                        break
                
                if has_conflict:
                    continue
                
                # Check lecturer conflict
                for existing in existing_slots:
                    if (existing['lecturer_id'] == conflicting_slot['lecturer_id'] and
                        existing['day'] == day and
                        existing['time_slot'] == time_slot and
                        existing['week'] == week):
                        has_conflict = True
                        break
                
                if not has_conflict:
                    resolved_slot = conflicting_slot.copy()
                    resolved_slot['day'] = day
                    resolved_slot['time_slot'] = time_slot
                    return True, resolved_slot
        
        return False, conflicting_slot
    
    def apply_constraints(self, timetable_slots: List[Dict], constraints_data: Dict) -> Tuple[List[Dict], List[Dict]]:
        """
        Apply constraints and try to resolve hard conflicts.
        Returns:
            valid_slots: List of slots that are placed without hard conflicts (or resolved).
            conflicts: List of conflict objects for slots that could not be placed.
        """
        valid_slots = []
        conflicts = []
        resolved_count = 0
        total_skipped = 0

        for slot in timetable_slots:
            # Check hard constraints against already placed slots
            hard_valid, hard_violations = self.check_hard_constraints(slot, valid_slots)

            if not hard_valid:
                # Try to resolve the conflict
                resolved = False
                resolved_slot = None

                # Try venue resolution first (most common)
                if 'venue_conflict' in hard_violations:
                    success, new_slot = self.resolve_venue_conflict(
                        slot,
                        constraints_data.get('venues', []),
                        valid_slots,
                        slot.get('week', 1)
                    )
                    if success:
                        resolved = True
                        resolved_slot = new_slot
                        resolved_count += 1

                # If still unresolved, try lecturer resolution
                if not resolved and 'lecturer_conflict' in hard_violations:
                    success, new_slot = self.resolve_lecturer_conflict(
                        slot,
                        constraints_data.get('lecturers', []),
                        valid_slots
                    )
                    if success:
                        resolved = True
                        resolved_slot = new_slot
                        resolved_count += 1

                # If still unresolved, try time resolution
                if not resolved:
                    success, new_slot = self.resolve_time_conflict(
                        slot,
                        valid_slots,
                        slot.get('week', 1)
                    )
                    if success:
                        resolved = True
                        resolved_slot = new_slot
                        resolved_count += 1

                if resolved:
                    # Add the resolved slot to valid list
                    valid_slots.append(resolved_slot)
                else:
                    # Cannot resolve – skip this slot and record as conflict
                    total_skipped += 1
                    conflicts.append({
                        'slot': slot,
                        'violations': hard_violations,
                        'type': 'hard',
                        'resolved': False
                    })
            else:
                # No hard conflict – add slot directly
                valid_slots.append(slot)

        print(f"Resolved {resolved_count} out of {len(timetable_slots) - total_skipped} conflicting slots (skipped {total_skipped})")
        return valid_slots, conflicts
    
    def optimize_schedule(self, slots: List[Dict], constraints_data: Dict) -> List[Dict]:
        """Optimize schedule using constraint propagation"""
        # Group slots by week
        slots_by_week = {}
        for slot in slots:
            week = slot['week']
            if week not in slots_by_week:
                slots_by_week[week] = []
            slots_by_week[week].append(slot)
        
        optimized_slots = []
        
        for week, week_slots in slots_by_week.items():
            # Apply constraint propagation for each week
            week_optimized = self.constraint_propagation(week_slots, constraints_data)
            optimized_slots.extend(week_optimized)
        
        return optimized_slots
    
    def constraint_propagation(self, slots: List[Dict], constraints_data: Dict) -> List[Dict]:
        """Apply constraint propagation algorithm"""
        if not slots:
            return []
        
        # Create variable domains
        variables = {}
        for slot in slots:
            var_id = f"{slot['unit_id']}_{slot.get('slot_id', id(slot))}"
            
            # Define possible values (different time slots)
            days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']
            time_slots = ['07:00-09:00', '09:00-11:00', '11:00-13:00',
                         '13:00-15:00', '15:00-17:00', '17:00-19:00']
            
            domain = []
            for day in days:
                for time_slot in time_slots:
                    domain.append({
                        'day': day,
                        'time_slot': time_slot,
                        'venue_id': slot['venue_id'],
                        'lecturer_id': slot['lecturer_id']
                    })
            
            variables[var_id] = {
                'domain': domain,
                'original': slot,
                'current': None
            }
        
        # Define constraints
        constraints = []
        
        # 1. No two slots in same venue at same time
        venue_slots = {}
        for var_id, var_data in variables.items():
            venue = var_data['original']['venue_id']
            if venue not in venue_slots:
                venue_slots[venue] = []
            venue_slots[venue].append(var_id)
        
        for venue, var_ids in venue_slots.items():
            if len(var_ids) > 1:
                constraints.append({
                    'type': 'all_different',
                    'variables': var_ids,
                    'attribute': 'time_slot_day',
                    'message': f'Venue {venue} cannot have multiple slots at same time'
                })
        
        # 2. No lecturer double booking
        lecturer_slots = {}
        for var_id, var_data in variables.items():
            lecturer = var_data['original']['lecturer_id']
            if lecturer not in lecturer_slots:
                lecturer_slots[lecturer] = []
            lecturer_slots[lecturer].append(var_id)
        
        for lecturer, var_ids in lecturer_slots.items():
            if len(var_ids) > 1:
                constraints.append({
                    'type': 'all_different',
                    'variables': var_ids,
                    'attribute': 'time_slot_day',
                    'message': f'Lecturer {lecturer} cannot teach multiple classes at same time'
                })
        
        # Apply AC-3 algorithm for arc consistency
        self.ac3_algorithm(variables, constraints)
        
        # Assign values using minimum remaining values heuristic
        self.assign_values(variables, constraints)
        
        # Convert back to slot format
        result = []
        for var_id, var_data in variables.items():
            if var_data['current']:
                slot = var_data['original'].copy()
                slot['day'] = var_data['current']['day']
                slot['time_slot'] = var_data['current']['time_slot']
                result.append(slot)
            else:
                # Keep original if no assignment found
                result.append(var_data['original'])
        
        return result
    
    def ac3_algorithm(self, variables: Dict, constraints: List[Dict]) -> bool:
        """Apply AC-3 algorithm for arc consistency"""
        queue = []
        
        # Initialize queue with all constraints
        for constraint in constraints:
            if constraint['type'] == 'all_different':
                for i in range(len(constraint['variables'])):
                    for j in range(len(constraint['variables'])):
                        if i != j:
                            queue.append((constraint['variables'][i], 
                                        constraint['variables'][j], 
                                        constraint))
        
        while queue:
            xi, xj, constraint = queue.pop(0)
            if self.revise(variables, xi, xj, constraint):
                if not variables[xi]['domain']:
                    return False  # No solution
                
                # Add neighboring constraints back to queue
                for other_constraint in constraints:
                    if other_constraint['type'] == 'all_different':
                        for var in other_constraint['variables']:
                            if var != xi and var != xj:
                                queue.append((var, xi, other_constraint))
        
        return True
    
    def revise(self, variables: Dict, xi: str, xj: str, constraint: Dict) -> bool:
        """Revise domain of xi based on constraint with xj"""
        revised = False
        to_remove = []
        
        for value_i in variables[xi]['domain']:
            conflict = True
            
            for value_j in variables[xj]['domain']:
                if self.satisfies_constraint(value_i, value_j, constraint):
                    conflict = False
                    break
            
            if conflict:
                to_remove.append(value_i)
                revised = True
        
        # Remove conflicting values
        for value in to_remove:
            variables[xi]['domain'].remove(value)
        
        return revised
    
    def satisfies_constraint(self, value1: Dict, value2: Dict, constraint: Dict) -> bool:
        """Check if two values satisfy the constraint"""
        if constraint['type'] == 'all_different':
            # Values must have different day/time_slot combination
            key1 = f"{value1['day']}_{value1['time_slot']}"
            key2 = f"{value2['day']}_{value2['time_slot']}"
            return key1 != key2
        
        return True
    
    def assign_values(self, variables: Dict, constraints: List[Dict]) -> bool:
        """Assign values to variables using MRV heuristic"""
        unassigned = {var_id for var_id in variables if not variables[var_id]['current']}
        
        if not unassigned:
            return True  # All assigned
        
        # Select variable with minimum remaining values (MRV)
        var_id = min(unassigned, key=lambda v: len(variables[v]['domain']))
        
        # Try values in order
        for value in variables[var_id]['domain']:
            # Check if value is consistent with constraints
            consistent = True
            for constraint in constraints:
                if constraint['type'] == 'all_different' and var_id in constraint['variables']:
                    for other_var in constraint['variables']:
                        if other_var != var_id and variables[other_var]['current']:
                            if not self.satisfies_constraint(value, variables[other_var]['current'], constraint):
                                consistent = False
                                break
                
                if not consistent:
                    break
            
            if consistent:
                variables[var_id]['current'] = value
                
                # Recursively assign remaining variables
                if self.assign_values(variables, constraints):
                    return True
                
                # Backtrack
                variables[var_id]['current'] = None
        
        return False