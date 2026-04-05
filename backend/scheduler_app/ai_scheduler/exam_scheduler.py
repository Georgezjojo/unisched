import random
import copy
from datetime import datetime, timedelta, date
from typing import List, Dict, Tuple, Optional, Set
from collections import defaultdict

from django.utils import timezone
from django.db.models import Count, Q
from ..models import (
    Unit, Student, Lecturer, Venue, StudentUnit, LecturerUnit,
    Exam, School, Department
)


class ExamScheduler:
    """
    Genetic algorithm‑based exam timetable generator.
    """
    # Time slots (start hour, end hour) – you can adjust these
    TIME_SLOTS = [
        (9, 11),   # 09:00–11:00
        (11, 13),  # 11:00–13:00
        (14, 16),  # 14:00–16:00
        (16, 18),  # 16:00–18:00
    ]
    # Days of week (Monday–Friday)
    DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']

    def __init__(self, scope_type: str, semester: int, academic_year: str,
                 start_date: date, end_date: date, exam_type: str,
                 school_id: int = None, department_id: int = None,
                 algorithm: str = 'genetic',
                 population_size: int = 50, generations: int = 200,
                 mutation_rate: float = 0.05, crossover_rate: float = 0.8):
        """
        Initialize the scheduler with parameters.
        :param scope_type: 'university', 'school', or 'department'
        :param semester: 1 or 2
        :param academic_year: e.g., "2025/2026"
        :param start_date: first possible exam date
        :param end_date: last possible exam date
        :param exam_type: 'cat' or 'exam'
        :param school_id: school ID (if scope is school)
        :param department_id: department ID (if scope is department)
        :param algorithm: 'genetic', 'constraint', or 'hybrid'
        :param population_size: GA population size
        :param generations: number of generations
        :param mutation_rate: probability of mutation
        :param crossover_rate: probability of crossover
        """
        self.scope_type = scope_type
        self.school_id = school_id
        self.department_id = department_id
        self.semester = semester
        self.academic_year = academic_year
        self.start_date = start_date
        self.end_date = end_date
        self.exam_type = exam_type
        self.algorithm = algorithm
        self.population_size = population_size
        self.generations = generations
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate

        # Data containers
        self.exams = []               # list of exam objects (to be scheduled)
        self.venues = []              # list of venue objects
        self.lecturers = []           # list of lecturer objects
        self.students = []            # list of student objects
        self.student_exam_map = {}    # student_id -> list of exam indices
        self.lecturer_exam_map = {}   # lecturer_id -> list of exam indices

        # Time slots as indices (0..N-1)
        self.time_slots = self._build_time_slots()

    def _build_time_slots(self) -> List[Dict]:
        """Create a list of all possible (day, time_slot) combos within the date range."""
        slots = []
        current_date = self.start_date
        while current_date <= self.end_date:
            if current_date.weekday() < 5:  # Monday=0, Friday=4
                day_name = self.DAYS[current_date.weekday()]
                for start_hour, end_hour in self.TIME_SLOTS:
                    slots.append({
                        'date': current_date,
                        'day': day_name,
                        'start_hour': start_hour,
                        'end_hour': end_hour,
                        'time_slot_str': f"{start_hour:02d}:00-{end_hour:02d}:00"
                    })
            current_date += timedelta(days=1)
        return slots

    def load_data(self):
        """Load exams, venues, lecturers, students from database based on scope."""
        # Determine which units to schedule exams for
        if self.scope_type == 'university':
            units = Unit.objects.filter(semester=self.semester)
        elif self.scope_type == 'school':
            school = School.objects.get(school_id=self.school_id)
            units = Unit.objects.filter(course__department__school=school, semester=self.semester)
        elif self.scope_type == 'department':
            department = Department.objects.get(department_id=self.department_id)
            units = Unit.objects.filter(course__department=department, semester=self.semester)
        else:
            raise ValueError("Invalid scope_type")

        # Create exam objects (only if the unit has enrolled students)
        self.exams = []
        for unit in units:
            # Count enrolled students
            student_count = StudentUnit.objects.filter(unit=unit).count()
            if student_count == 0:
                continue
            # Get primary lecturer(s) – for simplicity, take first
            lecturer_units = LecturerUnit.objects.filter(unit=unit, is_primary=True).select_related('lecturer')
            if not lecturer_units.exists():
                lecturer = None
            else:
                lecturer = lecturer_units.first().lecturer
            self.exams.append({
                'id': str(unit.unit_id),
                'unit': unit,
                'code': unit.code,
                'name': unit.name,
                'students': student_count,
                'lecturer': lecturer,
                'duration_hours': unit.weekly_hours  # approximate – exam duration could be fixed
            })

        # Load venues
        venues_qs = Venue.objects.filter(is_active=True)
        if self.scope_type == 'university':
            pass  # all venues
        elif self.scope_type == 'school':
            school = School.objects.get(school_id=self.school_id)
            venues_qs = venues_qs.filter(Q(school=school) | Q(is_shared=True))
        elif self.scope_type == 'department':
            department = Department.objects.get(department_id=self.department_id)
            venues_qs = venues_qs.filter(Q(school=department.school) | Q(is_shared=True))
        self.venues = list(venues_qs)

        # Load lecturers (for availability, but not strictly necessary)
        self.lecturers = list(Lecturer.objects.all())

        # Build student‑exam mapping (to check student conflicts)
        self.student_exam_map = defaultdict(list)
        self.lecturer_exam_map = defaultdict(list)

        # For each exam, fetch students
        for idx, exam in enumerate(self.exams):
            unit = exam['unit']
            student_ids = StudentUnit.objects.filter(unit=unit).values_list('student_id', flat=True)
            for sid in student_ids:
                self.student_exam_map[sid].append(idx)
            if exam['lecturer']:
                self.lecturer_exam_map[exam['lecturer'].lecturer_id].append(idx)

    def _fitness(self, chromosome):
        """
        Evaluate a chromosome (list of assignments).
        Chromosome is a list of (time_slot_index, venue_index) for each exam.
        Returns a score (higher is better).
        """
        # Hard constraints penalties
        hard_penalty = 0
        # Soft constraints rewards
        soft_reward = 0

        # Keep track of assigned exams per time slot and venue
        time_slot_assignments = defaultdict(list)  # time_slot_index -> list of exam indices
        venue_assignments = defaultdict(list)      # venue_index -> list of (time_slot_index, exam_idx)

        # Also track student and lecturer conflicts
        student_conflicts = set()
        lecturer_conflicts = set()

        for exam_idx, assignment in enumerate(chromosome):
            if assignment is None:
                continue
            time_slot_idx, venue_idx = assignment
            exam = self.exams[exam_idx]
            venue = self.venues[venue_idx]

            # Hard: venue capacity
            if venue.capacity < exam['students']:
                hard_penalty += 100

            # Record assignments
            time_slot_assignments[time_slot_idx].append(exam_idx)
            venue_assignments[venue_idx].append((time_slot_idx, exam_idx))

            # Check student conflicts: if two exams for same student share the same time slot
            student_ids_for_exam = self.get_student_ids_for_exam(exam)
            for sid in student_ids_for_exam:
                # Check if this student already has an exam in this time slot
                for other_idx in self.student_exam_map.get(sid, []):
                    if other_idx == exam_idx:
                        continue
                    other_assignment = chromosome[other_idx]
                    if other_assignment and other_assignment[0] == time_slot_idx:
                        # Conflict: same student, same time slot
                        conflict_key = (sid, time_slot_idx)
                        if conflict_key not in student_conflicts:
                            student_conflicts.add(conflict_key)
                            hard_penalty += 200

            # Check lecturer conflicts
            if exam['lecturer']:
                lec_id = exam['lecturer'].lecturer_id
                for other_idx in self.lecturer_exam_map.get(lec_id, []):
                    if other_idx == exam_idx:
                        continue
                    other_assignment = chromosome[other_idx]
                    if other_assignment and other_assignment[0] == time_slot_idx:
                        conflict_key = (lec_id, time_slot_idx)
                        if conflict_key not in lecturer_conflicts:
                            lecturer_conflicts.add(conflict_key)
                            hard_penalty += 200

        # Hard: venue double‑booking
        for venue_idx, assignments in venue_assignments.items():
            time_slots_used = set()
            for time_slot_idx, exam_idx in assignments:
                if time_slot_idx in time_slots_used:
                    hard_penalty += 100
                else:
                    time_slots_used.add(time_slot_idx)

        # Soft rewards: spread exams evenly, use large venues for large classes
        # For simplicity, we reward using a venue with capacity just above the class size
        for exam_idx, assignment in enumerate(chromosome):
            if assignment is None:
                continue
            time_slot_idx, venue_idx = assignment
            exam = self.exams[exam_idx]
            venue = self.venues[venue_idx]
            # Reward: venue capacity >= 1.2 * students
            if venue.capacity >= exam['students'] * 1.2:
                soft_reward += 5

        total_fitness = 10000 - hard_penalty + soft_reward
        return max(0, total_fitness)

    def get_student_ids_for_exam(self, exam):
        """Return list of student IDs for the given exam."""
        # We can store this in a cache
        if 'student_ids' not in exam:
            unit = exam['unit']
            exam['student_ids'] = list(StudentUnit.objects.filter(unit=unit).values_list('student_id', flat=True))
        return exam['student_ids']

    def generate_initial_population(self):
        """Create initial random chromosomes."""
        population = []
        for _ in range(self.population_size):
            chromosome = []
            for exam in self.exams:
                # Randomly choose a time slot and a venue
                if self.time_slots and self.venues:
                    time_slot_idx = random.randrange(len(self.time_slots))
                    venue_idx = random.randrange(len(self.venues))
                    chromosome.append((time_slot_idx, venue_idx))
                else:
                    chromosome.append(None)
            population.append(chromosome)
        return population

    def mutate(self, chromosome):
        """Randomly change assignments for some exams."""
        for i in range(len(chromosome)):
            if random.random() < self.mutation_rate:
                if self.time_slots and self.venues:
                    time_slot_idx = random.randrange(len(self.time_slots))
                    venue_idx = random.randrange(len(self.venues))
                    chromosome[i] = (time_slot_idx, venue_idx)
                else:
                    chromosome[i] = None
        return chromosome

    def crossover(self, parent1, parent2):
        """Single‑point crossover."""
        point = random.randint(1, len(parent1)-1)
        child1 = parent1[:point] + parent2[point:]
        child2 = parent2[:point] + parent1[point:]
        return child1, child2

    def select_parent(self, population, fitnesses):
        """Tournament selection."""
        tournament_size = 5
        candidates = random.sample(range(len(population)), tournament_size)
        best_idx = max(candidates, key=lambda i: fitnesses[i])
        return copy.deepcopy(population[best_idx])

    def run(self):
        """
        Run the genetic algorithm and return a list of scheduled exams.
        """
        self.load_data()
        if not self.exams or not self.time_slots or not self.venues:
            return []  # nothing to schedule

        population = self.generate_initial_population()
        best_fitness = -1
        best_chromosome = None
        perfect_fitness = 10000  # maximum possible (no hard penalties)

        for gen in range(self.generations):
            fitnesses = [self._fitness(chrom) for chrom in population]
            # Track best
            gen_best_idx = max(range(len(fitnesses)), key=lambda i: fitnesses[i])
            gen_best_fitness = fitnesses[gen_best_idx]
            if gen_best_fitness > best_fitness:
                best_fitness = gen_best_fitness
                best_chromosome = copy.deepcopy(population[gen_best_idx])

            # Early stop if perfect fitness reached
            if best_fitness >= perfect_fitness:
                break

            # Create new population
            new_population = []
            # Elitism: keep best chromosome
            new_population.append(copy.deepcopy(population[gen_best_idx]))

            while len(new_population) < self.population_size:
                parent1 = self.select_parent(population, fitnesses)
                parent2 = self.select_parent(population, fitnesses)
                if random.random() < self.crossover_rate:
                    child1, child2 = self.crossover(parent1, parent2)
                else:
                    child1, child2 = parent1, parent2
                child1 = self.mutate(child1)
                child2 = self.mutate(child2)
                new_population.append(child1)
                if len(new_population) < self.population_size:
                    new_population.append(child2)
            population = new_population

        # Build final result
        result = []
        for idx, assignment in enumerate(best_chromosome):
            if assignment is None:
                continue
            time_slot_idx, venue_idx = assignment
            time_slot = self.time_slots[time_slot_idx]
            venue = self.venues[venue_idx]
            exam = self.exams[idx]
            result.append({
                'unit': exam['unit'],
                'venue': venue,
                'date': time_slot['date'],
                'day': time_slot['day'],
                'start_time': f"{time_slot['start_hour']:02d}:00",
                'end_time': f"{time_slot['end_hour']:02d}:00",
                'duration_minutes': (time_slot['end_hour'] - time_slot['start_hour']) * 60,
                'exam_type': self.exam_type,
                'seat_number': None  # optional
            })
        return result


# ====== Convenience function ======
def generate_exam_timetable(scope_type: str, semester: int, academic_year: str,
                            start_date: date, end_date: date, exam_type: str,
                            school_id: int = None, department_id: int = None,
                            algorithm: str = 'genetic') -> List[Dict]:
    """
    Run the exam scheduler and return a list of scheduled exam dicts.
    """
    scheduler = ExamScheduler(
        scope_type=scope_type,
        semester=semester,
        academic_year=academic_year,
        start_date=start_date,
        end_date=end_date,
        exam_type=exam_type,
        school_id=school_id,
        department_id=department_id,
        algorithm=algorithm
    )
    scheduled = scheduler.run()
    return scheduled