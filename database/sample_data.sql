-- Sample Data for Testing
-- University of Embu Timetable System

-- Insert additional sample data for testing

-- 1. Additional Schools and Departments
INSERT IGNORE INTO scheduler_app_school (school_id, name, code, created_at) VALUES
(UUID(), 'School of Medicine', 'SOM', NOW()),
(UUID(), 'School of Environmental Studies', 'SOES', NOW());

INSERT IGNORE INTO scheduler_app_department (department_id, name, code, school_id, created_at)
SELECT 
    UUID(),
    CASE s.code
        WHEN 'SOM' THEN 'Department of Medicine'
        WHEN 'SOES' THEN 'Department of Environmental Science'
    END,
    CASE s.code
        WHEN 'SOM' THEN 'MED'
        WHEN 'SOES' THEN 'ENV'
    END,
    s.school_id,
    NOW()
FROM scheduler_app_school s
WHERE s.code IN ('SOM', 'SOES');

-- 2. Additional Courses
INSERT IGNORE INTO scheduler_app_course (course_id, name, code, department_id, level, duration_years, created_at)
SELECT 
    UUID(),
    CASE d.code
        WHEN 'MED' THEN 'Bachelor of Medicine and Bachelor of Surgery'
        WHEN 'ENV' THEN 'Bachelor of Environmental Science'
    END,
    CASE d.code
        WHEN 'MED' THEN 'MBChB'
        WHEN 'ENV' THEN 'BES'
    END,
    d.department_id,
    '1',
    5, -- Medicine is 5 years
    NOW()
FROM scheduler_app_department d
WHERE d.code IN ('MED', 'ENV');

-- 3. Additional Venues with Special Facilities
INSERT IGNORE INTO scheduler_app_venue (venue_id, name, code, venue_type, capacity, location, school_id, facilities, is_active, created_at)
SELECT 
    UUID(),
    'Medical Lecture Theater',
    'MLT01',
    'amphitheater',
    300,
    'Medicine Building, Ground Floor',
    s.school_id,
    '["Projector", "Sound System", "Microphones", "Recording Equipment", "Medical Display"]',
    1,
    NOW()
FROM scheduler_app_school s
WHERE s.code = 'SOM';

INSERT IGNORE INTO scheduler_app_venue (venue_id, name, code, venue_type, capacity, location, school_id, facilities, is_active, created_at)
SELECT 
    UUID(),
    'Environmental Lab',
    'ENVLAB01',
    'lab',
    25,
    'Environmental Studies Building, Room 101',
    s.school_id,
    '["Lab Equipment", "Microscopes", "Computers", "Projector", "Safety Equipment"]',
    1,
    NOW()
FROM scheduler_app_school s
WHERE s.code = 'SOES';

-- 4. Additional Units for Medical Course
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
    SELECT 'Human Anatomy' AS unit_name, 'MED101' AS unit_code, 4 AS credit_hours, 4 AS weekly_hours, 1 AS semester, 1 AS year_of_study UNION
    SELECT 'Physiology' AS unit_name, 'MED102' AS unit_code, 4 AS credit_hours, 4 AS weekly_hours, 1 AS semester, 1 AS year_of_study UNION
    SELECT 'Biochemistry' AS unit_name, 'MED103' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 1 AS semester, 1 AS year_of_study UNION
    SELECT 'Community Health' AS unit_name, 'MED104' AS unit_code, 3 AS credit_hours, 3 AS weekly_hours, 1 AS semester, 1 AS year_of_study
) AS units
WHERE c.code = 'MBChB';

-- 5. Additional Lecturers for Medicine
INSERT IGNORE INTO scheduler_app_customuser (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, user_id, role, phone_number, is_verified)
VALUES
(201, 'pbkdf2_sha256$600000$med1$hashed', NULL, 0, 'dr_smith', 'Dr. Robert', 'Smith', 'r.smith@embu.ac.ke', 0, 1, NOW(), UUID(), 'lecturer', '+254778901234', 1),
(202, 'pbkdf2_sha256$600000$med2$hashed', NULL, 0, 'prof_jones', 'Prof. Elizabeth', 'Jones', 'e.jones@embu.ac.ke', 0, 1, NOW(), UUID(), 'lecturer', '+254789012345', 1);

INSERT IGNORE INTO scheduler_app_lecturer (lecturer_id, user_id, department_id, title, specialization, max_weekly_hours, office_location, availability_matrix)
SELECT 
    UUID(),
    u.id,
    d.department_id,
    CASE u.username
        WHEN 'dr_smith' THEN 'Doctor'
        WHEN 'prof_jones' THEN 'Professor'
    END,
    CASE u.username
        WHEN 'dr_smith' THEN 'Human Anatomy, Surgery'
        WHEN 'prof_jones' THEN 'Physiology, Medical Research'
    END,
    18, -- Medical lecturers often have clinical duties
    CONCAT('Medical Building, Room ', 
           CASE u.username
               WHEN 'dr_smith' THEN '201'
               WHEN 'prof_jones' THEN '202'
           END),
    '{"monday": {"unavailable": ["07:00-11:00"]}, "wednesday": {"unavailable": ["13:00-15:00"]}, "clinical_days": ["tuesday", "thursday"]}'
FROM scheduler_app_customuser u
JOIN scheduler_app_department d ON d.code = 'MED'
WHERE u.username IN ('dr_smith', 'prof_jones');

-- 6. Assign Medical Lecturers to Units
INSERT IGNORE INTO scheduler_app_lecturerunit (lecturer_unit_id, lecturer_id, unit_id, preference_score, is_primary, assigned_at)
SELECT 
    UUID(),
    l.lecturer_id,
    u.unit_id,
    CASE 
        WHEN (l.user_id = 201 AND u.code IN ('MED101', 'MED103')) THEN 10
        WHEN (l.user_id = 202 AND u.code IN ('MED102', 'MED104')) THEN 9
        ELSE 5
    END,
    CASE 
        WHEN (l.user_id = 201 AND u.code IN ('MED101', 'MED103')) THEN 1
        WHEN (l.user_id = 202 AND u.code IN ('MED102', 'MED104')) THEN 1
        ELSE 0
    END,
    NOW()
FROM scheduler_app_lecturer l
CROSS JOIN scheduler_app_unit u
WHERE u.code LIKE 'MED%'
AND (
    (l.user_id = 201 AND u.code IN ('MED101', 'MED103')) OR
    (l.user_id = 202 AND u.code IN ('MED102', 'MED104'))
);

-- 7. Additional Students for Medicine
INSERT IGNORE INTO scheduler_app_customuser (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, user_id, role, phone_number, is_verified)
SELECT 
    id + 300,
    CONCAT('pbkdf2_sha256$600000$medstu', id, '$hashed'),
    NULL,
    0,
    CONCAT('medstudent', id),
    FIRST_NAME,
    LAST_NAME,
    CONCAT('medstudent', id, '@embu.ac.ke'),
    0,
    1,
    NOW(),
    UUID(),
    'student',
    CONCAT('+2547', LPAD(1600000 + id, 7, '0')),
    1
FROM (
    SELECT 1 AS id, 'Grace' AS FIRST_NAME, 'Omondi' AS LAST_NAME UNION
    SELECT 2, 'Brian', 'Kipchoge' UNION
    SELECT 3, 'Susan', 'Wairimu' UNION
    SELECT 4, 'Paul', 'Kibet' UNION
    SELECT 5, 'Esther', 'Chebet'
) AS med_students;

INSERT IGNORE INTO scheduler_app_student (student_id, user_id, registration_number, course_id, year_of_study, current_semester, enrollment_date)
SELECT 
    UUID(),
    u.id,
    CONCAT('B141/', LPAD(u.id - 300, 5, '0'), '/2024'),
    c.course_id,
    1,
    1,
    '2024-09-01'
FROM scheduler_app_customuser u
JOIN scheduler_app_course c ON c.code = 'MBChB'
WHERE u.username LIKE 'medstudent%'
AND u.id BETWEEN 301 AND 305;

-- 8. Register Medical Students for Units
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
AND u.code LIKE 'MED%'
AND s.user_id BETWEEN 301 AND 305;

-- 9. Create Additional Timetables
INSERT IGNORE INTO scheduler_app_timetable (timetable_id, name, semester, academic_year, school_id, status, generated_by_id, generated_at, ai_model_version, constraints_applied)
SELECT 
    UUID(),
    'Medicine - Semester 1 2024/2025',
    1,
    '2024/2025',
    s.school_id,
    'generated',
    (SELECT id FROM scheduler_app_customuser WHERE username = 'timetabler'),
    NOW(),
    'GA_v1.0',
    '{"fitness_score": 92.3, "conflicts_resolved": 8, "total_conflicts": 10, "total_slots": 32}'
FROM scheduler_app_school s
WHERE s.code = 'SOM';

-- 10. Create School Events (Venue Bookings)
INSERT IGNORE INTO scheduler_app_schoolevent (event_id, title, event_type, venue_id, school_id, start_datetime, end_datetime, organizer_id, description, created_at)
SELECT 
    UUID(),
    'Medical Conference 2024',
    'conference',
    v.venue_id,
    s.school_id,
    '2024-10-15 09:00:00',
    '2024-10-15 17:00:00',
    (SELECT id FROM scheduler_app_customuser WHERE username = 'admin'),
    'Annual Medical Conference for all medical students and staff',
    NOW()
FROM scheduler_app_school s
JOIN scheduler_app_venue v ON v.school_id = s.school_id AND v.code = 'MLT01'
WHERE s.code = 'SOM';

INSERT IGNORE INTO scheduler_app_schoolevent (event_id, title, event_type, venue_id, school_id, start_datetime, end_datetime, organizer_id, description, created_at)
SELECT 
    UUID(),
    'Environmental Workshop',
    'workshop',
    v.venue_id,
    s.school_id,
    '2024-10-20 10:00:00',
    '2024-10-20 14:00:00',
    (SELECT id FROM scheduler_app_customuser WHERE username = 'admin'),
    'Workshop on Environmental Conservation and Sustainability',
    NOW()
FROM scheduler_app_school s
JOIN scheduler_app_venue v ON v.school_id = s.school_id AND v.code = 'ENVLAB01'
WHERE s.code = 'SOES';

-- 11. Create Notifications for Various Scenarios
INSERT IGNORE INTO scheduler_app_notification (notification_id, user_id, notification_type, channel, title, message, data, sent_via_sms, sent_via_email, read, scheduled_for, sent_at, created_at)
SELECT 
    UUID(),
    u.id,
    'system_alert',
    'email',
    'System Maintenance Scheduled',
    'Dear ' || u.first_name || ',\n\nThe timetable system will undergo maintenance on Saturday, 26th October 2024 from 2:00 AM to 4:00 AM.\n\nThe system will be unavailable during this period.\n\nWe apologize for any inconvenience.\n\nIT Department, University of Embu',
    '{"maintenance_date": "2024-10-26", "start_time": "02:00", "end_time": "04:00", "type": "scheduled_maintenance"}',
    0,
    1,
    0,
    NOW(),
    NOW(),
    NOW()
FROM scheduler_app_customuser u
WHERE u.role IN ('admin', 'timetable_head', 'hod');

-- 12. Create Exam Schedule Notifications
INSERT IGNORE INTO scheduler_app_notification (notification_id, user_id, notification_type, channel, title, message, data, sent_via_sms, sent_via_email, read, scheduled_for, sent_at, created_at)
SELECT 
    UUID(),
    u.id,
    'exam_reminder',
    'all',
    'Final Examination Schedule Released',
    'The final examination schedule for Semester 1 2024/2025 has been published.\n\nPlease check the timetable system for your exam dates, times, and venues.\n\nRemember to bring your student ID to all exams.\n\nBest of luck in your preparations!',
    '{"exam_period": "Weeks 13-14", "semester": "1", "academic_year": "2024/2025"}',
    1,
    1,
    0,
    NOW(),
    NOW(),
    NOW()
FROM scheduler_app_customuser u
WHERE u.role = 'student';

-- 13. Create System Logs for Testing
INSERT IGNORE INTO scheduler_app_systemlog (log_id, log_type, user_id, action, details, ip_address, created_at)
VALUES
(UUID(), 'conflict_resolution', 2, 'Resolved venue conflict', '{"conflict_type": "venue_double_booking", "venue": "LH01", "resolved_by": "AI_scheduler", "alternative_venue": "LH03"}', '127.0.0.1', NOW()),
(UUID(), 'notification_sent', NULL, 'Bulk notifications sent', '{"count": 150, "type": "exam_reminder", "success_rate": "98%"}', '127.0.0.1', NOW()),
(UUID(), 'user_action', 101, 'Student viewed timetable', '{"student_id": "B141/00001/2024", "timetable": "Computer Science - Semester 1 2024/2025"}', '192.168.1.100', NOW());

-- 14. Update Notification Preferences with Varied Settings
UPDATE scheduler_app_notificationpreference np
JOIN scheduler_app_customuser u ON u.id = np.user_id
SET 
    np.receive_sms = CASE WHEN u.role = 'student' THEN 1 ELSE 0 END,
    np.morning_reminder = CASE WHEN u.role IN ('student', 'lecturer') THEN 1 ELSE 0 END,
    np.pre_class_reminder = CASE WHEN u.role = 'student' THEN 1 ELSE 0 END,
    np.venue_change_alerts = 1,
    np.timetable_update_alerts = 1
WHERE u.role IN ('student', 'lecturer', 'hod');

-- Display sample data summary
SELECT 
    'Sample data added successfully' AS message,
    (SELECT COUNT(*) FROM scheduler_app_school) AS total_schools,
    (SELECT COUNT(*) FROM scheduler_app_department) AS total_departments,
    (SELECT COUNT(*) FROM scheduler_app_course) AS total_courses,
    (SELECT COUNT(*) FROM scheduler_app_unit) AS total_units,
    (SELECT COUNT(*) FROM scheduler_app_lecturer) AS total_lecturers,
    (SELECT COUNT(*) FROM scheduler_app_student) AS total_students,
    (SELECT COUNT(*) FROM scheduler_app_venue) AS total_venues,
    (SELECT COUNT(*) FROM scheduler_app_timetable) AS total_timetables,
    (SELECT COUNT(*) FROM scheduler_app_schoolevent) AS total_events,
    (SELECT COUNT(*) FROM scheduler_app_notification) AS total_notifications;