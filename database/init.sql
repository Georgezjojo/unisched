-- University Timetable System Database Initialization Script
-- University of Embu
-- Created: 2024

-- Enable foreign key checks
SET FOREIGN_KEY_CHECKS = 0;

-- Create database if not exists
CREATE DATABASE IF NOT EXISTS university_timetable_db 
CHARACTER SET utf8mb4 
COLLATE utf8mb4_unicode_ci;

USE university_timetable_db;

-- Table: users (Custom user model extending Django's AbstractUser)
-- Note: Django will create this table with migrations
-- This SQL is for reference and manual setup if needed

-- Create Schools
INSERT IGNORE INTO scheduler_app_school (school_id, name, code, created_at) VALUES
(UUID(), 'School of Agriculture', 'SOA', NOW()),
(UUID(), 'School of Pure & Applied Sciences', 'SPAS', NOW()),
(UUID(), 'School of Business & Economics', 'SBE', NOW()),
(UUID(), 'School of Nursing', 'SON', NOW()),
(UUID(), 'School of Education & Social Sciences', 'SESS', NOW()),
(UUID(), 'School of Engineering', 'SOE', NOW()),
(UUID(), 'School of Law', 'SOL', NOW());

-- Create sample departments for each school
INSERT IGNORE INTO scheduler_app_department (department_id, name, code, school_id, created_at)
SELECT 
    UUID(),
    CASE school_code
        WHEN 'SOA' THEN 'Department of Agricultural Economics'
        WHEN 'SPAS' THEN 'Department of Computer Science'
        WHEN 'SBE' THEN 'Department of Business Administration'
        WHEN 'SON' THEN 'Department of Nursing Sciences'
        WHEN 'SESS' THEN 'Department of Education'
        WHEN 'SOE' THEN 'Department of Civil Engineering'
        WHEN 'SOL' THEN 'Department of Law'
    END,
    CASE school_code
        WHEN 'SOA' THEN 'AGEC'
        WHEN 'SPAS' THEN 'CSC'
        WHEN 'SBE' THEN 'BAD'
        WHEN 'SON' THEN 'NUR'
        WHEN 'SESS' THEN 'EDU'
        WHEN 'SOE' THEN 'CVE'
        WHEN 'SOL' THEN 'LAW'
    END,
    school_id,
    NOW()
FROM scheduler_app_school;

-- Create sample courses
INSERT IGNORE INTO scheduler_app_course (course_id, name, code, department_id, level, duration_years, created_at)
SELECT 
    UUID(),
    CASE d.code
        WHEN 'AGEC' THEN 'Bachelor of Science in Agricultural Economics'
        WHEN 'CSC' THEN 'Bachelor of Science in Computer Science'
        WHEN 'BAD' THEN 'Bachelor of Business Administration'
        WHEN 'NUR' THEN 'Bachelor of Science in Nursing'
        WHEN 'EDU' THEN 'Bachelor of Education (Arts)'
        WHEN 'CVE' THEN 'Bachelor of Science in Civil Engineering'
        WHEN 'LAW' THEN 'Bachelor of Laws'
    END,
    CASE d.code
        WHEN 'AGEC' THEN 'BSC-AGEC'
        WHEN 'CSC' THEN 'BSC-CS'
        WHEN 'BAD' THEN 'BBA'
        WHEN 'NUR' THEN 'BSC-N'
        WHEN 'EDU' THEN 'BED-ARTS'
        WHEN 'CVE' THEN 'BSC-CE'
        WHEN 'LAW' THEN 'LLB'
    END,
    d.department_id,
    '1', -- Level 100
    4,
    NOW()
FROM scheduler_app_department d;

-- Create sample venues for each school
INSERT IGNORE INTO scheduler_app_venue (venue_id, name, code, venue_type, capacity, location, school_id, facilities, is_active, created_at)
SELECT 
    UUID(),
    CONCAT('Lecture Hall ', (ROW_NUMBER() OVER (PARTITION BY s.school_id ORDER BY s.school_id))),
    CONCAT('LH', LPAD((ROW_NUMBER() OVER (PARTITION BY s.school_id ORDER BY s.school_id)), 2, '0')),
    'lecture_hall',
    CASE 
        WHEN (ROW_NUMBER() OVER (PARTITION BY s.school_id ORDER BY s.school_id)) % 3 = 0 THEN 100
        WHEN (ROW_NUMBER() OVER (PARTITION BY s.school_id ORDER BY s.school_id)) % 3 = 1 THEN 150
        ELSE 200
    END,
    CONCAT(s.name, ' Building, Floor ', (ROW_NUMBER() OVER (PARTITION BY s.school_id ORDER BY s.school_id)) % 3 + 1),
    s.school_id,
    '["Projector", "Whiteboard", "Sound System"]',
    1,
    NOW()
FROM scheduler_app_school s
CROSS JOIN (SELECT 1 UNION SELECT 2 UNION SELECT 3 UNION SELECT 4 UNION SELECT 5) AS numbers;

-- Also add some laboratories
INSERT IGNORE INTO scheduler_app_venue (venue_id, name, code, venue_type, capacity, location, school_id, facilities, is_active, created_at)
SELECT 
    UUID(),
    CONCAT(s.code, ' Lab ', (ROW_NUMBER() OVER (PARTITION BY s.school_id ORDER BY s.school_id))),
    CONCAT('LAB', LPAD((ROW_NUMBER() OVER (PARTITION BY s.school_id ORDER BY s.school_id)), 2, '0')),
    'lab',
    40,
    CONCAT(s.name, ' Building, Ground Floor'),
    s.school_id,
    '["Computers", "Projector", "Lab Equipment"]',
    1,
    NOW()
FROM scheduler_app_school s
WHERE s.code IN ('SPAS', 'SOE', 'SOA')
CROSS JOIN (SELECT 1 UNION SELECT 2) AS numbers;

-- Create sample units for Computer Science course
INSERT IGNORE INTO scheduler_app_unit (unit_id, name, code, course_id, unit_type, credit_hours, weekly_hours, semester, year_of_study, created_at)
SELECT 
    UUID(),
    unit_name,
    unit_code,
    c.course_id,
    'core',
    credit_hours,
    weekly_hours,
    semester,
    year_of_study,
    NOW()
FROM scheduler_app_course c
CROSS JOIN (
    -- Year 1, Semester 1
    SELECT 'Introduction to Programming' AS unit_name, 'CSC101' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 1 AS semester, 1 AS year_of_study UNION
    SELECT 'Computer Applications' AS unit_name, 'CSC102' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 1 AS semester, 1 AS year_of_study UNION
    SELECT 'Discrete Mathematics' AS unit_name, 'CSC103' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 1 AS semester, 1 AS year_of_study UNION
    SELECT 'Communication Skills' AS unit_name, 'CSC104' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 1 AS semester, 1 AS year_of_study UNION
    
    -- Year 1, Semester 2
    SELECT 'Data Structures and Algorithms' AS unit_name, 'CSC105' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 2 AS semester, 1 AS year_of_study UNION
    SELECT 'Database Systems' AS unit_name, 'CSC106' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 2 AS semester, 1 AS year_of_study UNION
    SELECT 'Object Oriented Programming' AS unit_name, 'CSC107' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 2 AS semester, 1 AS year_of_study UNION
    
    -- Year 2, Semester 1
    SELECT 'Operating Systems' AS unit_name, 'CSC201' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 1 AS semester, 2 AS year_of_study UNION
    SELECT 'Computer Networks' AS unit_name, 'CSC202' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 1 AS semester, 2 AS year_of_study UNION
    SELECT 'Software Engineering' AS unit_name, 'CSC203' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 1 AS semester, 2 AS year_of_study UNION
    
    -- Year 2, Semester 2
    SELECT 'Web Technologies' AS unit_name, 'CSC204' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 2 AS semester, 2 AS year_of_study UNION
    SELECT 'Mobile Application Development' AS unit_name, 'CSC205' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 2 AS semester, 2 AS year_of_study UNION
    SELECT 'Artificial Intelligence' AS unit_name, 'CSC206' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 2 AS semester, 2 AS year_of_study
) AS units
WHERE c.code = 'BSC-CS';

-- Create admin user (password: admin123)
-- Note: Password will be hashed by Django
INSERT IGNORE INTO scheduler_app_customuser (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, user_id, role, phone_number, is_verified)
VALUES (
    1,
    'pbkdf2_sha256$600000$abc123def456ghi789$hashedpasswordhere', -- This should be the actual hashed password
    NULL,
    1,
    'admin',
    'System',
    'Administrator',
    'admin@embu.ac.ke',
    1,
    1,
    NOW(),
    UUID(),
    'admin',
    '+254712345678',
    1
);

-- Create sample timetabler user
INSERT IGNORE INTO scheduler_app_customuser (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, user_id, role, phone_number, is_verified)
SELECT 
    2,
    'pbkdf2_sha256$600000$xyz789abc456def123$hashedpasswordhere', -- Hashed password
    NULL,
    0,
    'timetabler',
    'John',
    'Timetabler',
    'timetabler@embu.ac.ke',
    1,
    1,
    NOW(),
    UUID(),
    'timetable_head',
    '+254723456789',
    1;

-- Create sample HOD user
INSERT IGNORE INTO scheduler_app_customuser (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, user_id, role, phone_number, is_verified)
SELECT 
    3,
    'pbkdf2_sha256$600000$mno456pqr789stu012$hashedpasswordhere', -- Hashed password
    NULL,
    0,
    'hod_cs',
    'Dr. Sarah',
    'Johnson',
    's.johnson@embu.ac.ke',
    0,
    1,
    NOW(),
    UUID(),
    'hod',
    '+254734567890',
    1;

-- Update department with HOD
UPDATE scheduler_app_department d
JOIN scheduler_app_customuser u ON u.username = 'hod_cs'
SET d.hod_id = u.id
WHERE d.code = 'CSC';

-- Create sample lecturer users
INSERT IGNORE INTO scheduler_app_customuser (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, user_id, role, phone_number, is_verified)
VALUES
(4, 'pbkdf2_sha256$600000$abc123$hashed1', NULL, 0, 'lecturer1', 'Prof. James', 'Mwangi', 'j.mwangi@embu.ac.ke', 0, 1, NOW(), UUID(), 'lecturer', '+254745678901', 1),
(5, 'pbkdf2_sha256$600000$def456$hashed2', NULL, 0, 'lecturer2', 'Dr. Mary', 'Wanjiku', 'm.wanjiku@embu.ac.ke', 0, 1, NOW(), UUID(), 'lecturer', '+254756789012', 1),
(6, 'pbkdf2_sha256$600000$ghi789$hashed3', NULL, 0, 'lecturer3', 'Mr. Peter', 'Kamau', 'p.kamau@embu.ac.ke', 0, 1, NOW(), UUID(), 'lecturer', '+254767890123', 1);

-- Create lecturer profiles
INSERT IGNORE INTO scheduler_app_lecturer (lecturer_id, user_id, department_id, title, specialization, max_weekly_hours, office_location, availability_matrix)
SELECT 
    UUID(),
    u.id,
    d.department_id,
    CASE u.username
        WHEN 'lecturer1' THEN 'Professor'
        WHEN 'lecturer2' THEN 'Doctor'
        WHEN 'lecturer3' THEN 'Mr.'
    END,
    CASE u.username
        WHEN 'lecturer1' THEN 'Artificial Intelligence, Machine Learning'
        WHEN 'lecturer2' THEN 'Database Systems, Software Engineering'
        WHEN 'lecturer3' THEN 'Web Development, Mobile Applications'
    END,
    20,
    CONCAT(d.code, ' Department, Room ', 
           CASE u.username
               WHEN 'lecturer1' THEN '101'
               WHEN 'lecturer2' THEN '102'
               WHEN 'lecturer3' THEN '103'
           END),
    '{"monday": {"unavailable": ["07:00-09:00"]}, "friday": {"unavailable": ["17:00-19:00"]}}'
FROM scheduler_app_customuser u
JOIN scheduler_app_department d ON d.code = 'CSC'
WHERE u.username IN ('lecturer1', 'lecturer2', 'lecturer3');

-- Assign lecturers to units
INSERT IGNORE INTO scheduler_app_lecturerunit (lecturer_unit_id, lecturer_id, unit_id, preference_score, is_primary, assigned_at)
SELECT 
    UUID(),
    l.lecturer_id,
    u.unit_id,
    CASE 
        WHEN (l.user_id = 4 AND u.code IN ('CSC101', 'CSC206')) THEN 9
        WHEN (l.user_id = 5 AND u.code IN ('CSC106', 'CSC203')) THEN 8
        WHEN (l.user_id = 6 AND u.code IN ('CSC204', 'CSC205')) THEN 10
        ELSE 5
    END,
    CASE 
        WHEN (l.user_id = 4 AND u.code IN ('CSC101', 'CSC206')) THEN 1
        WHEN (l.user_id = 5 AND u.code IN ('CSC106', 'CSC203')) THEN 1
        WHEN (l.user_id = 6 AND u.code IN ('CSC204', 'CSC205')) THEN 1
        ELSE 0
    END,
    NOW()
FROM scheduler_app_lecturer l
CROSS JOIN scheduler_app_unit u
WHERE u.code IN ('CSC101', 'CSC102', 'CSC103', 'CSC104', 'CSC105', 'CSC106', 'CSC107', 
                 'CSC201', 'CSC202', 'CSC203', 'CSC204', 'CSC205', 'CSC206')
AND (
    (l.user_id = 4 AND u.code IN ('CSC101', 'CSC103', 'CSC201', 'CSC206')) OR
    (l.user_id = 5 AND u.code IN ('CSC102', 'CSC106', 'CSC203', 'CSC105')) OR
    (l.user_id = 6 AND u.code IN ('CSC104', 'CSC107', 'CSC202', 'CSC204', 'CSC205'))
);

-- Create sample student users
INSERT IGNORE INTO scheduler_app_customuser (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, user_id, role, phone_number, is_verified)
SELECT 
    id + 100,
    CONCAT('pbkdf2_sha256$600000$student', id, '$hashed'),
    NULL,
    0,
    CONCAT('student', id),
    FIRST_NAME,
    LAST_NAME,
    CONCAT('student', id, '@embu.ac.ke'),
    0,
    1,
    NOW(),
    UUID(),
    'student',
    CONCAT('+2547', LPAD(1500000 + id, 7, '0')),
    1
FROM (
    SELECT 1 AS id, 'John' AS FIRST_NAME, 'Doe' AS LAST_NAME UNION
    SELECT 2, 'Jane', 'Smith' UNION
    SELECT 3, 'Robert', 'Johnson' UNION
    SELECT 4, 'Mary', 'Williams' UNION
    SELECT 5, 'Michael', 'Brown' UNION
    SELECT 6, 'Sarah', 'Jones' UNION
    SELECT 7, 'David', 'Miller' UNION
    SELECT 8, 'Lisa', 'Davis' UNION
    SELECT 9, 'James', 'Garcia' UNION
    SELECT 10, 'Patricia', 'Rodriguez'
) AS students;

-- Create student profiles
INSERT IGNORE INTO scheduler_app_student (student_id, user_id, registration_number, course_id, year_of_study, current_semester, enrollment_date)
SELECT 
    UUID(),
    u.id,
    CONCAT('B141/', LPAD(u.id - 100, 5, '0'), '/2024'),
    c.course_id,
    1,
    1,
    '2024-09-01'
FROM scheduler_app_customuser u
JOIN scheduler_app_course c ON c.code = 'BSC-CS'
WHERE u.username LIKE 'student%'
AND u.id BETWEEN 101 AND 110;

-- Register students for Year 1, Semester 1 units
INSERT IGNORE INTO scheduler_app_studentunit (student_unit_id, student_id, unit_id, registration_date, status)
SELECT 
    UUID(),
    s.student_id,
    u.unit_id,
    NOW(),
    'registered'
FROM scheduler_app_student s
CROSS JOIN scheduler_app_unit u
WHERE u.semester = 1 
AND u.year_of_study = 1
AND u.code IN ('CSC101', 'CSC102', 'CSC103', 'CSC104')
AND s.user_id BETWEEN 101 AND 110;

-- Create notification preferences for all users
INSERT IGNORE INTO scheduler_app_notificationpreference (preference_id, user_id, receive_sms, receive_email, receive_push, morning_reminder, pre_class_reminder, venue_change_alerts, timetable_update_alerts, created_at)
SELECT 
    UUID(),
    u.id,
    1,
    1,
    0,
    1,
    1,
    1,
    1,
    NOW()
FROM scheduler_app_customuser u
WHERE u.id IN (SELECT id FROM scheduler_app_customuser WHERE role IN ('student', 'lecturer', 'hod', 'timetable_head', 'admin'));

-- Create sample timetable
INSERT IGNORE INTO scheduler_app_timetable (timetable_id, name, semester, academic_year, school_id, status, generated_by_id, generated_at, ai_model_version, constraints_applied)
SELECT 
    UUID(),
    'Computer Science - Semester 1 2024/2025',
    1,
    '2024/2025',
    s.school_id,
    'published',
    (SELECT id FROM scheduler_app_customuser WHERE username = 'timetabler'),
    NOW(),
    'GA_v1.0',
    '{"fitness_score": 85.5, "conflicts_resolved": 12, "total_conflicts": 15, "total_slots": 45}'
FROM scheduler_app_school s
WHERE s.code = 'SPAS';

-- Create sample timetable slots
INSERT IGNORE INTO scheduler_app_timetableslot (slot_id, timetable_id, unit_id, lecturer_id, venue_id, day, time_slot, week_number, topic, is_cat, cat_type, is_exam, created_at)
SELECT 
    UUID(),
    t.timetable_id,
    u.unit_id,
    l.lecturer_id,
    v.venue_id,
    day,
    time_slot,
    week_number,
    CONCAT('Introduction to ', 
           CASE u.code
               WHEN 'CSC101' THEN 'Programming Concepts'
               WHEN 'CSC102' THEN 'Computer Applications'
               WHEN 'CSC103' THEN 'Discrete Structures'
               WHEN 'CSC104' THEN 'Effective Communication'
               ELSE 'the Unit'
           END),
    0,
    NULL,
    0,
    NOW()
FROM scheduler_app_timetable t
CROSS JOIN (
    -- Sample schedule for CSC101
    SELECT 'CSC101' AS unit_code, 'lecturer1' AS lecturer_username, 'LH01' AS venue_code, 'monday' AS day, '09:00-11:00' AS time_slot, 1 AS week_number UNION
    SELECT 'CSC101', 'lecturer1', 'LH01', 'wednesday', '09:00-11:00', 1 UNION
    SELECT 'CSC101', 'lecturer1', 'LH01', 'monday', '09:00-11:00', 2 UNION
    SELECT 'CSC101', 'lecturer1', 'LH01', 'wednesday', '09:00-11:00', 2 UNION
    
    -- Sample schedule for CSC102
    SELECT 'CSC102', 'lecturer2', 'LH02', 'tuesday', '11:00-13:00', 1 UNION
    SELECT 'CSC102', 'lecturer2', 'LH02', 'thursday', '11:00-13:00', 1 UNION
    SELECT 'CSC102', 'lecturer2', 'LH02', 'tuesday', '11:00-13:00', 2 UNION
    SELECT 'CSC102', 'lecturer2', 'LH02', 'thursday', '11:00-13:00', 2
) AS schedule
JOIN scheduler_app_unit u ON u.code = schedule.unit_code
JOIN scheduler_app_customuser cu ON cu.username = schedule.lecturer_username
JOIN scheduler_app_lecturer l ON l.user_id = cu.id
JOIN scheduler_app_venue v ON v.code = schedule.venue_code AND v.school_id = t.school_id
WHERE t.name = 'Computer Science - Semester 1 2024/2025';

-- Create CAT slots
INSERT IGNORE INTO scheduler_app_timetableslot (slot_id, timetable_id, unit_id, lecturer_id, venue_id, day, time_slot, week_number, topic, is_cat, cat_type, is_exam, created_at)
SELECT 
    UUID(),
    t.timetable_id,
    u.unit_id,
    l.lecturer_id,
    v.venue_id,
    'monday',
    '09:00-11:00',
    6, -- CAT 1 week
    'CAT 1 Examination',
    1,
    'cat1',
    0,
    NOW()
FROM scheduler_app_timetable t
JOIN scheduler_app_unit u ON u.code = 'CSC101'
JOIN scheduler_app_customuser cu ON cu.username = 'lecturer1'
JOIN scheduler_app_lecturer l ON l.user_id = cu.id
JOIN scheduler_app_venue v ON v.code = 'LH01' AND v.school_id = t.school_id
WHERE t.name = 'Computer Science - Semester 1 2024/2025';

-- Create sample notifications
INSERT IGNORE INTO scheduler_app_notification (notification_id, user_id, notification_type, channel, title, message, data, sent_via_sms, sent_via_email, read, scheduled_for, sent_at, created_at)
SELECT 
    UUID(),
    u.id,
    'class_reminder',
    'email',
    'Welcome to University Timetable System',
    'Dear ' || u.first_name || ',\n\nWelcome to the University of Embu Timetable System. Your account has been activated successfully.\n\nPlease login to view your schedule and set your preferences.\n\nBest regards,\nTimetable Office',
    '{"type": "welcome", "system": "timetable"}',
    0,
    1,
    0,
    NOW(),
    NOW(),
    NOW()
FROM scheduler_app_customuser u
WHERE u.id BETWEEN 101 AND 110; -- Students

-- Create system logs
INSERT IGNORE INTO scheduler_app_systemlog (log_id, log_type, user_id, action, details, ip_address, created_at)
VALUES
(UUID(), 'system_startup', NULL, 'System initialized', '{"version": "1.0.0", "timestamp": "' || NOW() || '"}', '127.0.0.1', NOW()),
(UUID(), 'user_action', 1, 'Admin login', '{"action": "login", "success": true}', '127.0.0.1', NOW()),
(UUID(), 'timetable_generation', 2, 'Generated timetable', '{"timetable": "Computer Science - Semester 1 2024/2025", "slots": 45}', '127.0.0.1', NOW());

-- Reset foreign key checks
SET FOREIGN_KEY_CHECKS = 1;

-- Display summary
SELECT 
    'Database initialized successfully' AS message,
    COUNT(DISTINCT s.school_id) AS schools,
    COUNT(DISTINCT d.department_id) AS departments,
    COUNT(DISTINCT c.course_id) AS courses,
    COUNT(DISTINCT u.unit_id) AS units,
    COUNT(DISTINCT l.lecturer_id) AS lecturers,
    COUNT(DISTINCT st.student_id) AS students,
    COUNT(DISTINCT v.venue_id) AS venues,
    COUNT(DISTINCT t.timetable_id) AS timetables
FROM scheduler_app_school s
LEFT JOIN scheduler_app_department d ON d.school_id = s.school_id
LEFT JOIN scheduler_app_course c ON c.department_id = d.department_id
LEFT JOIN scheduler_app_unit u ON u.course_id = c.course_id
LEFT JOIN scheduler_app_lecturer l ON l.department_id = d.department_id
LEFT JOIN scheduler_app_student st ON st.course_id = c.course_id
LEFT JOIN scheduler_app_venue v ON v.school_id = s.school_id
LEFT JOIN scheduler_app_timetable t ON t.school_id = s.school_id;