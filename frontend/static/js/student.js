// ============================================
// Student Dashboard and Management
// Handles units, attendance, grades, notices, and student timetable
// ============================================

console.log('student.js loaded');

// Global variables for caching data
let studentUnits = [];
let studentAttendance = [];
let studentGrades = [];
let studentNotices = [];
let studentTimetableSlots = [];     // all slots from API
let currentTimetableWeek = 1;       // current displayed week
let totalWeeks = 16;

// Helper: escape HTML
function safeEscapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Helper: format date
function formatDate(dateString) {
    const d = new Date(dateString);
    return d.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

// Helper: get attendance badge class
function getAttendanceClass(percentage) {
    if (percentage >= 85) return 'badge-excellent';
    if (percentage >= 70) return 'badge-good';
    if (percentage >= 50) return 'badge-warning';
    return 'badge-danger';
}

// Safe toast / message
function safeShowMessage(message, type = 'info') {
    try {
        if (typeof window.showToast === 'function') {
            window.showToast(message, type);
        } else if (typeof showToast === 'function') {
            showToast(message, type);
        } else {
            alert(`[${type.toUpperCase()}] ${message}`);
        }
    } catch (e) {
        alert(`[${type.toUpperCase()}] ${message}`);
    }
}

// Authentication helper
function getAuthManager() {
    if (typeof authManager !== 'undefined' && authManager && authManager.authenticatedFetch) {
        return authManager;
    }
    return null;
}

// ==================== INITIALIZATION ====================
document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('unitsTable')) loadEnrolledUnits();
    if (document.getElementById('attendanceTable')) loadAttendance();
    if (document.getElementById('gradesTable')) loadGrades();
    if (document.getElementById('noticesContainer')) loadNotices();
    if (document.getElementById('studentTimetable')) loadStudentTimetable();
    setupEventListeners();
});

function setupEventListeners() {
    const semesterFilter = document.getElementById('semesterFilter');
    if (semesterFilter) {
        semesterFilter.addEventListener('change', () => {
            if (document.getElementById('unitsTable')) loadEnrolledUnits(semesterFilter.value);
            if (document.getElementById('gradesTable')) loadGrades(semesterFilter.value);
        });
    }
}

// ==================== UNITS ====================
async function loadEnrolledUnits(semester = '') {
    const table = document.getElementById('unitsTable');
    if (!table) return;
    table.innerHTML = '<tr><td colspan="6" class="text-center py-4"><div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div></td></tr>';

    const auth = getAuthManager();
    if (!auth) {
        table.innerHTML = '<tr><td colspan="6" class="text-center text-danger">Authentication error</td></tr>';
        return;
    }

    try {
        let url = '/api/student/units/';
        if (semester) url += `?semester=${semester}`;
        const response = await auth.authenticatedFetch(url);
        if (!response.ok) throw new Error('Failed to load units');
        const data = await response.json();
        studentUnits = Array.isArray(data) ? data : (data.results || data.units || []);

        if (!studentUnits.length) {
            table.innerHTML = '<tr><td colspan="6" class="text-center py-4 text-muted">No units enrolled.</td></tr>';
            return;
        }

        let html = '';
        studentUnits.forEach(unit => {
            const lecturer = unit.lecturer_name || unit.lecturer || '—';
            const schedule = unit.schedule_summary || unit.schedule || '—';
            const venue = unit.venue_name || unit.venue || '—';
            const attendance = unit.attendance_percentage || 0;
            html += `
                <tr>
                    <td>${safeEscapeHtml(unit.code)}</td>
                    <td>${safeEscapeHtml(unit.name)}</td>
                    <td>${safeEscapeHtml(lecturer)}</td>
                    <td>${safeEscapeHtml(schedule)}</td>
                    <td>${safeEscapeHtml(venue)}</td>
                    <td><span class="attendance-badge ${getAttendanceClass(attendance)}">${attendance}%</span></td>
                </tr>`;
        });
        table.innerHTML = html;
    } catch (error) {
        console.error('Error loading units:', error);
        table.innerHTML = '<tr><td colspan="6" class="text-center py-4 text-danger">Failed to load units. Please try again.</td></tr>';
    }
}

// ==================== ATTENDANCE ====================
async function loadAttendance(semester = '') {
    const table = document.getElementById('attendanceTable');
    if (!table) return;
    table.innerHTML = '<tr><td colspan="3" class="text-center py-4"><div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div></td></tr>';

    const auth = getAuthManager();
    if (!auth) {
        table.innerHTML = '<td><td colspan="3" class="text-center text-danger">Authentication error</td></tr>';
        return;
    }

    try {
        let url = '/api/student/attendance/';
        if (semester) url += `?semester=${semester}`;
        const response = await auth.authenticatedFetch(url);
        if (!response.ok) throw new Error('Failed to load attendance');
        const data = await response.json();
        studentAttendance = Array.isArray(data) ? data : (data.results || data.attendance || []);

        if (!studentAttendance.length) {
            table.innerHTML = '<tr><td colspan="3" class="text-center py-4 text-muted">No attendance records found.</td></tr>';
            return;
        }

        let html = '';
        studentAttendance.forEach(record => {
            const unitDisplay = `${safeEscapeHtml(record.unit_code)} – ${safeEscapeHtml(record.unit_name)}`;
            html += `
                <tr>
                    <td>${unitDisplay}</td>
                    <td>${safeEscapeHtml(record.date)}</td>
                    <td><span class="attendance-status status-${record.status}">${safeEscapeHtml(record.status)}</span></td>
                </tr>`;
        });
        table.innerHTML = html;
    } catch (error) {
        console.error('Error loading attendance:', error);
        table.innerHTML = '<tr><td colspan="3" class="text-center py-4 text-danger">Failed to load attendance. Please try again.</td></tr>';
    }
}

// ==================== GRADES ====================
async function loadGrades(semester = '') {
    const table = document.getElementById('gradesTable');
    if (!table) return;
    table.innerHTML = '<tr><td colspan="7" class="text-center py-4"><div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div></td></tr>';

    const auth = getAuthManager();
    if (!auth) {
        table.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Authentication error</td></tr>';
        return;
    }

    try {
        let url = '/api/student/grades/';
        if (semester) url += `?semester=${semester}`;
        const response = await auth.authenticatedFetch(url);
        if (!response.ok) throw new Error('Failed to load grades');
        const data = await response.json();
        studentGrades = Array.isArray(data) ? data : (data.results || data.grades || []);

        if (!studentGrades.length) {
            table.innerHTML = '<tr><td colspan="7" class="text-center py-4 text-muted">No grades available.</td></tr>';
            return;
        }

        let html = '';
        studentGrades.forEach(grade => {
            html += `
                <tr>
                    <td>${safeEscapeHtml(grade.unit_code)}</td>
                    <td>${safeEscapeHtml(grade.unit_name)}</td>
                    <td>${grade.cat1 !== null ? grade.cat1 : '—'}</td>
                    <td>${grade.cat2 !== null ? grade.cat2 : '—'}</td>
                    <td>${grade.exam !== null ? grade.exam : '—'}</td>
                    <td><strong>${grade.total !== null ? grade.total : '—'}</strong></td>
                    <td>${grade.grade || '—'}</td>
                </tr>`;
        });
        table.innerHTML = html;
    } catch (error) {
        console.error('Error loading grades:', error);
        table.innerHTML = '<tr><td colspan="7" class="text-center py-4 text-danger">Failed to load grades. Please try again.</td></tr>';
    }
}

// ==================== NOTICES ====================
async function loadNotices() {
    const container = document.getElementById('noticesContainer');
    if (!container) return;
    container.innerHTML = '<div class="text-center py-4"><div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div></div>';

    const auth = getAuthManager();
    if (!auth) {
        container.innerHTML = '<p class="text-center text-danger">Authentication error</p>';
        return;
    }

    try {
        const response = await auth.authenticatedFetch('/api/notices/');
        if (response.status === 404) {
            container.innerHTML = `
                <div class="empty-state"><div class="empty-icon">📢</div><h5>No notices</h5><p class="text-muted">There are no announcements at this time.</p></div>
            `;
            return;
        }
        if (!response.ok) throw new Error('Failed to load notices');
        const data = await response.json();
        studentNotices = Array.isArray(data) ? data : (data.results || data.notices || []);

        if (!studentNotices.length) {
            container.innerHTML = `<div class="empty-state"><div class="empty-icon">📢</div><h5>No notices</h5><p class="text-muted">There are no announcements at this time.</p></div>`;
            return;
        }

        let html = '';
        studentNotices.forEach(notice => {
            const content = notice.message || notice.content || '';
            html += `<div class="notice-item"><h5>${safeEscapeHtml(notice.title)}</h5><p>${safeEscapeHtml(content)}</p><small class="text-muted">${formatDate(notice.created_at)}</small></div>`;
        });
        container.innerHTML = html;
    } catch (error) {
        console.error('Error loading notices:', error);
        container.innerHTML = '<p class="text-center text-danger">Failed to load notices.</p>';
    }
}

// ==================== STUDENT TIMETABLE ====================
async function loadStudentTimetable() {
    const container = document.getElementById('studentTimetable');
    if (!container) return;
    container.innerHTML = '<div class="text-center py-4"><div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div></div>';

    const auth = getAuthManager();
    if (!auth) {
        container.innerHTML = '<p class="text-center text-danger">Authentication error</p>';
        return;
    }

    try {
        const response = await auth.authenticatedFetch('/api/timetables/student/');
        if (!response.ok) {
            if (response.status === 404) {
                container.innerHTML = `<div class="empty-state"><div class="empty-icon">📅</div><h5>No published timetable</h5><p class="text-muted">Your timetable will appear here once classes are scheduled and published.</p></div>`;
                return;
            }
            throw new Error('Failed to load timetable');
        }

        const data = await response.json();
        if (!data.success || !data.timetable) {
            container.innerHTML = `<div class="empty-state"><div class="empty-icon">📅</div><h5>No timetable available</h5><p class="text-muted">Your timetable will appear here once published.</p></div>`;
            return;
        }

        const timetable = data.timetable;
        const slotsByDay = timetable.slots_by_day;
        if (!slotsByDay || Object.keys(slotsByDay).length === 0) {
            container.innerHTML = `<div class="empty-state"><div class="empty-icon">📅</div><h5>No classes scheduled</h5><p class="text-muted">Your timetable is empty.</p></div>`;
            return;
        }

        let allSlots = [];
        for (const [day, daySlots] of Object.entries(slotsByDay)) {
            daySlots.forEach(slot => {
                allSlots.push({ ...slot, day, week: slot.week_number || 1 });
            });
        }

        const weeks = [...new Set(allSlots.map(s => s.week))];
        if (weeks.length) {
            currentTimetableWeek = Math.min(...weeks);
            totalWeeks = Math.max(...weeks);
        } else {
            currentTimetableWeek = 1;
            totalWeeks = 1;
        }
        studentTimetableSlots = allSlots;

        let html = `
            <div class="timetable-controls mb-3">
                <div class="btn-group">
                    <button class="btn btn-sm btn-outline-primary" id="studentPrevWeekBtn"><i class="fas fa-chevron-left"></i> Prev Week</button>
                    <span class="btn btn-sm btn-light" id="studentWeekDisplay">Week ${currentTimetableWeek}</span>
                    <button class="btn btn-sm btn-outline-primary" id="studentNextWeekBtn">Next Week <i class="fas fa-chevron-right"></i></button>
                </div>
                <div class="btn-group ms-2">
                    <button class="btn btn-sm btn-outline-secondary" id="studentWeekViewBtn">Week View</button>
                    <button class="btn btn-sm btn-outline-secondary" id="studentDayViewBtn">Day View</button>
                </div>
            </div>
            <div id="studentTimetableContent" class="timetable-content"></div>
        `;
        container.innerHTML = html;

        const getCurrentWeekSlots = () => studentTimetableSlots.filter(s => s.week === currentTimetableWeek);

        const renderWeekView = () => {
            const slots = getCurrentWeekSlots();
            const days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'];
            const dayLabels = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
            let timeSlotsSet = new Set();
            slots.forEach(slot => timeSlotsSet.add(slot.time_slot));
            const timeSlots = Array.from(timeSlotsSet).sort((a,b) => {
                const startA = parseInt(a.split('-')[0].split(':')[0]);
                const startB = parseInt(b.split('-')[0].split(':')[0]);
                return startA - startB;
            });
            const grid = {};
            days.forEach(day => {
                grid[day] = {};
                timeSlots.forEach(ts => grid[day][ts] = []);
            });
            slots.forEach(slot => {
                if (grid[slot.day] && grid[slot.day][slot.time_slot]) grid[slot.day][slot.time_slot].push(slot);
            });

            let tableHtml = '<div class="table-responsive"><table class="table table-bordered timetable-table"><thead><tr><th>Time</th>';
            dayLabels.forEach(day => tableHtml += `<th>${day}</th>`);
            tableHtml += '</tr></thead><tbody>';
            for (const timeSlot of timeSlots) {
                tableHtml += `<tr><td class="time-slot">${timeSlot}</td>`;
                for (const day of days) {
                    const slotsHere = grid[day][timeSlot];
                    if (slotsHere.length) {
                        tableHtml += '<td class="slot-cell">';
                        slotsHere.forEach(slot => {
                            tableHtml += `<div class="slot-item" onclick="window.showStudentClassDetails('${slot.slot_id}')"><div class="unit-code">${safeEscapeHtml(slot.unit_code)}</div><div class="venue">${safeEscapeHtml(slot.venue_name)}</div></div>`;
                        });
                        tableHtml += '</td>';
                    } else {
                        tableHtml += '<td class="empty-slot">—</td>';
                    }
                }
                tableHtml += '</tr>';
            }
            tableHtml += '</tbody></table></div>';
            document.getElementById('studentTimetableContent').innerHTML = tableHtml;
        };

        const renderDayView = (day = 'monday') => {
            const slots = getCurrentWeekSlots().filter(s => s.day === day);
            if (!slots.length) {
                document.getElementById('studentTimetableContent').innerHTML = `<div class="empty-state">No classes for ${day}</div>`;
                return;
            }
            slots.sort((a,b) => a.time_slot.localeCompare(b.time_slot));
            let html = '<div class="day-schedule list-group">';
            slots.forEach(slot => {
                html += `<div class="list-group-item" onclick="window.showStudentClassDetails('${slot.slot_id}')">
                            <div class="d-flex justify-content-between"><strong>${safeEscapeHtml(slot.unit_code)} – ${safeEscapeHtml(slot.unit_name)}</strong><span class="badge bg-primary">${slot.time_slot}</span></div>
                            <div>Venue: ${safeEscapeHtml(slot.venue_name)}</div>
                            <div>Lecturer: ${safeEscapeHtml(slot.lecturer_name)}</div>
                         </div>`;
            });
            html += '</div>';
            document.getElementById('studentTimetableContent').innerHTML = html;
        };

        let currentView = 'week';
        let currentDay = 'monday';

        const updateDisplay = () => {
            document.getElementById('studentWeekDisplay').textContent = `Week ${currentTimetableWeek}`;
            if (currentView === 'week') renderWeekView();
            else renderDayView(currentDay);
        };

        document.getElementById('studentPrevWeekBtn').addEventListener('click', () => {
            if (currentTimetableWeek > 1) { currentTimetableWeek--; updateDisplay(); }
            else safeShowMessage('Already at first week', 'info');
        });
        document.getElementById('studentNextWeekBtn').addEventListener('click', () => {
            if (currentTimetableWeek < totalWeeks) { currentTimetableWeek++; updateDisplay(); }
            else safeShowMessage('Already at last week', 'info');
        });
        document.getElementById('studentWeekViewBtn').addEventListener('click', () => {
            currentView = 'week';
            document.getElementById('studentWeekViewBtn').classList.add('active');
            document.getElementById('studentDayViewBtn').classList.remove('active');
            updateDisplay();
        });
        document.getElementById('studentDayViewBtn').addEventListener('click', () => {
            currentView = 'day';
            document.getElementById('studentDayViewBtn').classList.add('active');
            document.getElementById('studentWeekViewBtn').classList.remove('active');
            updateDisplay();
        });

        const controlsDiv = document.querySelector('#studentTimetable .timetable-controls');
        if (controlsDiv && !document.getElementById('studentDaySelector')) {
            const daySelector = document.createElement('select');
            daySelector.id = 'studentDaySelector';
            daySelector.className = 'form-select form-select-sm ms-2';
            daySelector.style.width = 'auto';
            daySelector.style.display = 'inline-block';
            const days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'];
            days.forEach(d => {
                const option = document.createElement('option');
                option.value = d;
                option.textContent = d.charAt(0).toUpperCase() + d.slice(1);
                if (d === currentDay) option.selected = true;
                daySelector.appendChild(option);
            });
            daySelector.addEventListener('change', (e) => {
                currentDay = e.target.value;
                if (currentView === 'day') renderDayView(currentDay);
            });
            controlsDiv.appendChild(daySelector);
        }
        updateDisplay();
    } catch (error) {
        console.error('Error loading student timetable:', error);
        container.innerHTML = '<p class="text-center text-danger">Failed to load timetable.</p>';
    }
}

// ==================== CLASS DETAILS MODAL (handles 404 gracefully) ====================
window.showStudentClassDetails = async function(slotId) {
    const auth = getAuthManager();
    if (!auth) {
        safeShowMessage('Authentication error', 'danger');
        return;
    }

    try {
        const response = await auth.authenticatedFetch(`/api/timetable-slots/${slotId}/`);
        if (!response.ok) {
            if (response.status === 404) {
                safeShowMessage('Class details not found. It may have been removed or is not available.', 'warning');
            } else {
                safeShowMessage('Failed to load class details.', 'danger');
            }
            return;
        }
        const slot = await response.json();

        const modalEl = document.getElementById('classDetailsModal');
        if (modalEl) {
            const titleEl = modalEl.querySelector('.modal-title');
            const bodyEl = modalEl.querySelector('.modal-body');
            if (titleEl) titleEl.textContent = `${slot.unit_code} - ${slot.unit_name}`;
            if (bodyEl) {
                bodyEl.innerHTML = `
                    <p><strong>Unit:</strong> ${safeEscapeHtml(slot.unit_name)} (${safeEscapeHtml(slot.unit_code)})</p>
                    <p><strong>Lecturer:</strong> ${safeEscapeHtml(slot.lecturer_name)}</p>
                    <p><strong>Time:</strong> ${slot.day.charAt(0).toUpperCase() + slot.day.slice(1)} ${slot.time_slot}</p>
                    <p><strong>Venue:</strong> ${safeEscapeHtml(slot.venue_name)}</p>
                    <p><strong>Topic:</strong> ${slot.topic || 'To be announced'}</p>
                `;
            }
            modalEl.style.display = 'block';
            document.body.style.overflow = 'hidden';
        } else {
            const msg = `${slot.unit_code}: ${slot.unit_name}\nLecturer: ${slot.lecturer_name}\nTime: ${slot.day} ${slot.time_slot}\nVenue: ${slot.venue_name}`;
            safeShowMessage(msg, 'info');
        }
    } catch (error) {
        console.error('Error fetching slot details:', error);
        safeShowMessage('Could not load class details due to network error.', 'danger');
    }
};

// Helper to close modal (if not already defined globally)
if (typeof window.closeModal !== 'function') {
    window.closeModal = function(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.style.display = 'none';
            document.body.style.overflow = '';
        }
    };
}

// ==================== COMPATIBILITY ====================
window.showClassDetails = window.showStudentClassDetails;