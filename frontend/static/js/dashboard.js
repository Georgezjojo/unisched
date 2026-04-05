// ============================================
// Dashboard Manager – Real Data Integration
// ============================================

class DashboardManager {
    constructor(role) {
        this.role = role;
        this.departmentId = this.getDepartmentId();
        this.schoolId = this.getSchoolId();
        this.stats = {};
        this.charts = {};
        this.currentTimetableWeek = 1;
        this.currentTimetableDay = this.getCurrentWeekday();
        this.totalWeeks = 16;
        this.daysOfWeek = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'];
        this.dayLabels = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
        this.timeSlots = ['07:00-09:00', '09:00-11:00', '11:00-13:00', '13:00-15:00', '15:00-17:00', '17:00-19:00'];
    }

    getCurrentWeekday() {
        const days = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];
        const today = new Date().getDay();
        let weekday = days[today];
        if (weekday === 'saturday' || weekday === 'sunday') return 'monday';
        return weekday;
    }

    getDepartmentId() {
        const el = document.querySelector('.hod-dashboard');
        return el ? el.dataset.departmentId : null;
    }

    getSchoolId() {
        const el = document.querySelector('.dean-dashboard, .university-timetabler-dashboard');
        return el ? el.dataset.schoolId : null;
    }

    async safeFetch(url, options = {}) {
        try {
            let token = null;
            if (typeof authManager !== 'undefined' && authManager.token) {
                token = authManager.token;
            } else {
                token = localStorage.getItem('access_token');
            }
            const headers = {
                'Content-Type': 'application/json',
                ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
                ...options.headers
            };
            const response = await fetch(url, { ...options, headers, credentials: 'include' });
            if (!response.ok) {
                if (response.status === 404) {
                    console.warn(`Endpoint ${url} not found (404).`);
                    return null;
                }
                if (response.status === 401) {
                    if (typeof authManager !== 'undefined' && authManager.refreshAccessToken) {
                        const refreshed = await authManager.refreshAccessToken();
                        if (refreshed) return this.safeFetch(url, options);
                    }
                    if (typeof authManager !== 'undefined' && authManager.logout) authManager.logout(true);
                    else {
                        localStorage.removeItem('access_token');
                        localStorage.removeItem('refresh_token');
                        window.location.href = '/login/';
                    }
                    return null;
                }
                console.error(`HTTP error ${response.status} from ${url}`);
                return null;
            }
            return await response.json();
        } catch (error) {
            console.error(`Network error fetching ${url}:`, error);
            return null;
        }
    }

    async initialize() {
        this.loadUserInfo();

        const [statsResult, activitiesResult, eventsResult] = await Promise.allSettled([
            this.loadStats(),
            this.loadActivities(),
            this.loadUpcomingEvents()
        ]);

        if (statsResult.status === 'rejected' || !statsResult.value) {
            this.useMockStats();
        }

        const rolePromises = [];
        switch (this.role) {
            case 'admin':
                rolePromises.push(this.loadSystemHealth());
                rolePromises.push(this.loadPendingApprovals());
                break;
            case 'hod':
                rolePromises.push(this.loadWorkload());
                rolePromises.push(this.loadTimetableRequests());
                rolePromises.push(this.loadTimetableOverview());
                break;
            case 'dean':
                rolePromises.push(this.loadSchoolStats());
                rolePromises.push(this.loadDepartments());
                rolePromises.push(this.loadSchoolTimetables());
                break;
            case 'university_timetabler':
                rolePromises.push(this.loadUniversityTimetablerData());
                rolePromises.push(this.loadDepartmentsForUniversity());
                rolePromises.push(this.loadSchoolTimetables());
                break;
            case 'lecturer':
                rolePromises.push(this.loadTodaySchedule());
                rolePromises.push(this.loadTeachingUnits());
                rolePromises.push(this.loadAnnouncements());
                this.updateWorkloadProgress();
                break;
            case 'student':
                rolePromises.push(this.loadTodaySchedule());
                rolePromises.push(this.loadEnrolledUnits());
                rolePromises.push(this.loadNotices());
                this.loadAcademicProgress();
                break;
        }

        if (rolePromises.length) await Promise.allSettled(rolePromises);
        this.initCharts();
        this.attachStatsClickHandlers();
    }

    async initPage() {
        const path = window.location.pathname;
        this.loadUserInfo();

        if (path.includes('/grades/')) await this.loadGrades();
        else if (path.includes('/exams/')) await this.loadExams();
        else if (path.includes('/attendance/')) await this.loadAttendance();
        else if (path.includes('/materials/')) await this.loadMaterials();
        else if (path.includes('/timetable/')) await this.loadTimetable();
        else if (path.includes('/dean/departments/')) await this.loadDepartments();
        else if (path.includes('/dean/timetables/')) await this.loadSchoolTimetables();
        else if (path.includes('/university-timetabler/')) {
            if (path.includes('/departments/')) await this.loadDepartmentsForUniversity();
            if (path.includes('/timetables/')) await this.loadSchoolTimetables();
        }
    }

    loadUserInfo() {
        const user = (typeof authManager !== 'undefined' && authManager.getCurrentUser) ? authManager.getCurrentUser() : null;
        if (!user) return;

        const fullName = user.name || `${user.first_name || ''} ${user.last_name || ''}`.trim() || 'User';
        const roleDisplay = user.role ? user.role.charAt(0).toUpperCase() + user.role.slice(1) : 'User';
        const email = user.email || '';

        ['userName', 'userNameSm', 'userMenuName'].forEach(id => {
            const el = document.getElementById(id);
            if (el) el.textContent = fullName;
        });
        ['userRole', 'userMenuRole'].forEach(id => {
            const el = document.getElementById(id);
            if (el) el.textContent = roleDisplay;
        });
        const emailEl = document.getElementById('userMenuEmail');
        if (emailEl) emailEl.textContent = email;

        const initials = fullName.split(' ').map(n => n[0]).join('').toUpperCase().slice(0,2);
        ['userAvatar', 'userAvatarSm', 'userAvatarMd'].forEach(id => {
            const el = document.getElementById(id);
            if (el) el.textContent = initials || 'U';
        });
    }

    async loadStats() {
        try {
            let url = `/api/dashboard/stats/?role=${this.role}`;
            if (this.departmentId) url += `&department_id=${this.departmentId}`;
            const stats = await this.safeFetch(url);
            if (!stats) return false;
            this.stats = stats;
            this.updateStatsCards(stats);
            return true;
        } catch (error) {
            console.error('Error loading stats:', error);
            return false;
        }
    }

    updateStatsCards(stats) {
        const mapping = {
            totalUsers: stats.total_users,
            totalLecturers: stats.lecturers || stats.total_lecturers,
            totalStudents: stats.students || stats.total_students,
            totalVenues: stats.total_venues,
            pendingRequests: stats.pending_requests,
            totalUnitsCount: stats.units,
            weeklyHours: stats.weekly_hours,
            upcomingClasses: stats.upcoming_classes,
            attendanceRate: stats.attendance_rate,
            weeklyClasses: stats.weekly_classes,
            upcomingExams: stats.upcoming_exams,
            totalCredits: stats.total_credits,
            completedCredits: stats.completed_credits,
            gpa: stats.gpa,
            departments: stats.departments,
            timetables: stats.timetables?.total || stats.timetables,
            timetableRequests: stats.timetable_requests,
        };
        for (const [id, value] of Object.entries(mapping)) {
            const el = document.getElementById(id);
            if (el && value !== undefined) el.textContent = value;
        }
    }

    attachStatsClickHandlers() {
        const handlers = {
            totalLecturers: () => this.switchSection('lecturers'),
            totalStudents: () => this.switchSection('students'),
            totalUnitsCount: () => this.switchSection('units'),
            departments: () => this.switchSection('departments'),
            timetables: () => this.switchSection('timetables'),
            pendingRequests: () => this.switchSection('requests'),
        };
        for (const [id, handler] of Object.entries(handlers)) {
            const el = document.getElementById(id);
            if (el && el.parentElement?.parentElement) {
                el.parentElement.parentElement.style.cursor = 'pointer';
                el.parentElement.parentElement.addEventListener('click', handler);
            }
        }
    }

    switchSection(sectionId) {
        if (typeof window.switchDashboardSection === 'function') {
            window.switchDashboardSection(sectionId);
        } else if (typeof window.switchSection === 'function') {
            window.switchSection(sectionId);
        } else {
            console.log(`Switch to section: ${sectionId}`);
        }
    }

    async loadActivities() {
        const container = document.querySelector('.activity-feed, #departmentActivities, #systemActivities');
        if (!container) return;

        let url = `/api/dashboard/activities/?role=${this.role}`;
        if (this.departmentId) url += `&department_id=${this.departmentId}`;
        const activities = await this.safeFetch(url);
        if (!activities || !activities.length) {
            container.innerHTML = '<div class="empty-state">No recent activities</div>';
            return;
        }

        container.innerHTML = activities.slice(0, 5).map(act => `
            <div class="activity-item">
                <div class="activity-time">${this.formatTimeAgo(act.timestamp)}</div>
                <div class="activity-content">
                    <span class="activity-user">${this.escapeHtml(act.user || 'System')}</span> ${this.escapeHtml(act.action)}
                </div>
            </div>
        `).join('');
    }

    async loadUpcomingEvents() {
        let containerId;
        if (this.role === 'student') containerId = 'nextClasses';
        else if (this.role === 'lecturer') containerId = 'upcomingClassesList';
        else containerId = 'upcomingEvents';
        const container = document.getElementById(containerId);
        if (!container) return;

        let url = `/api/dashboard/upcoming-events/?role=${this.role}`;
        if (this.departmentId) url += `&department_id=${this.departmentId}`;
        const events = await this.safeFetch(url);
        if (!events || !events.length) {
            container.innerHTML = '<div class="empty-state">No upcoming events</div>';
            return;
        }

        container.innerHTML = events.slice(0, 3).map(event => `
            <div class="event-item" onclick="window.location.href='${event.link || '#'}'">
                <div class="event-date">
                    <span class="day">${new Date(event.date).getDate()}</span>
                    <span class="month">${new Date(event.date).toLocaleString('default', { month: 'short' })}</span>
                </div>
                <div class="event-details">
                    <h5>${this.escapeHtml(event.title)}</h5>
                    <p>${this.escapeHtml(event.description)}</p>
                </div>
            </div>
        `).join('');
    }

    async loadTodaySchedule() {
        const containerId = (this.role === 'student') ? 'todaySchedule' : 'dailySchedule';
        const container = document.getElementById(containerId);
        if (!container) return;

        let endpoint;
        if (this.role === 'student') endpoint = '/api/timetables/student/';
        else if (this.role === 'lecturer') endpoint = '/api/timetables/lecturer/';
        else return;

        const data = await this.safeFetch(endpoint);
        if (!data || !data.success || !data.timetable) {
            container.innerHTML = '<div class="empty-state">No classes today</div>';
            return;
        }

        const today = new Date().toLocaleDateString('en-US', { weekday: 'long' }).toLowerCase();
        const dayMap = { monday: 'monday', tuesday: 'tuesday', wednesday: 'wednesday', thursday: 'thursday', friday: 'friday' };
        const todayKey = dayMap[today];
        if (!todayKey) {
            container.innerHTML = '<div class="empty-state">No classes on weekends</div>';
            return;
        }

        const slotsByDay = data.timetable.slots_by_day;
        const todaySlots = slotsByDay[todayKey] || [];

        if (todaySlots.length === 0) {
            container.innerHTML = '<div class="empty-state">No classes today</div>';
            return;
        }

        container.innerHTML = todaySlots.map(slot => `
            <div class="schedule-item" onclick="window.showClassDetails('${slot.slot_id}')">
                <div class="schedule-time">${slot.time_slot}</div>
                <div class="schedule-details">
                    <h5>${this.escapeHtml(slot.unit_code)} – ${this.escapeHtml(slot.unit_name)}</h5>
                    <p>📍 ${this.escapeHtml(slot.venue_name)} • 👨‍🏫 ${this.escapeHtml(slot.lecturer_name)}</p>
                </div>
                <div class="schedule-status status-upcoming">Upcoming</div>
            </div>
        `).join('');
    }

    async loadTimetable() {
        const container = document.getElementById('timetableView') || document.querySelector('.timetable-container');
        if (!container) return;

        let endpoint;
        if (this.role === 'student') endpoint = '/api/timetables/student/';
        else if (this.role === 'lecturer') endpoint = '/api/timetables/lecturer/';
        else if (this.role === 'dean') endpoint = '/api/deans/timetables/';
        else if (this.role === 'university_timetabler') endpoint = '/api/timetables/';
        else endpoint = '/api/timetables/';

        const data = await this.safeFetch(endpoint);
        if (!data) {
            container.innerHTML = '<div class="alert alert-warning">Unable to load timetable data.</div>';
            return;
        }

        if (this.role === 'student' || this.role === 'lecturer') {
            let slotsByDay = null;
            if (this.role === 'student') {
                if (!data.timetable || !data.timetable.slots_by_day) {
                    container.innerHTML = '<div class="alert alert-warning">No timetable found.</div>';
                    return;
                }
                slotsByDay = data.timetable.slots_by_day;
            } else if (this.role === 'lecturer') {
                if (!data.timetable || !data.timetable.slots_by_week) {
                    container.innerHTML = '<div class="alert alert-warning">No timetable found.</div>';
                    return;
                }
                const byWeek = data.timetable.slots_by_week;
                slotsByDay = {};
                for (const week in byWeek) {
                    for (const day in byWeek[week]) {
                        if (!slotsByDay[day]) slotsByDay[day] = [];
                        slotsByDay[day].push(...byWeek[week][day]);
                    }
                }
            }

            if (!slotsByDay) {
                container.innerHTML = '<div class="alert alert-warning">No timetable data available.</div>';
                return;
            }

            const daysOrder = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'];
            const dayLabels = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
            const timeSlots = [...new Set(Object.values(slotsByDay).flat().map(s => s.time_slot))].sort();

            let html = `
                <div class="timetable-controls mb-3">
                    <div class="btn-group">
                        <button class="btn btn-sm btn-outline-primary" id="prevWeekBtn"><i class="fas fa-chevron-left"></i> Prev Week</button>
                        <span class="btn btn-sm btn-light" id="weekDisplay">Week ${this.currentTimetableWeek}</span>
                        <button class="btn btn-sm btn-outline-primary" id="nextWeekBtn">Next Week <i class="fas fa-chevron-right"></i></button>
                    </div>
                    <div class="btn-group ms-2">
                        <button class="btn btn-sm btn-outline-secondary" id="weekViewBtn">Week View</button>
                        <button class="btn btn-sm btn-outline-secondary" id="dayViewBtn">Day View</button>
                    </div>
                    <div id="daySelector" class="btn-group ms-2" style="display: none;"></div>
                </div>
                <div id="timetableContent" class="timetable-content"></div>
            `;
            container.innerHTML = html;

            const daySelector = document.getElementById('daySelector');
            daySelector.innerHTML = this.dayLabels.map((label, idx) => `
                <button class="btn btn-sm btn-outline-secondary day-btn" data-day="${this.daysOfWeek[idx]}">${label}</button>
            `).join('');

            document.querySelectorAll('.day-btn').forEach(btn => {
                btn.addEventListener('click', () => {
                    this.currentTimetableDay = btn.dataset.day;
                    document.querySelectorAll('.day-btn').forEach(b => b.classList.remove('active'));
                    btn.classList.add('active');
                    if (currentView === 'day') renderDayView();
                });
            });

            const renderWeekView = () => {
                const slots = [];
                for (const [day, daySlots] of Object.entries(slotsByDay)) {
                    daySlots.forEach(slot => slots.push({ ...slot, day }));
                }
                const filteredSlots = slots.filter(s => !s.week_number || s.week_number === this.currentTimetableWeek);
                const grid = {};
                daysOrder.forEach(day => {
                    grid[day] = {};
                    timeSlots.forEach(ts => grid[day][ts] = []);
                });
                filteredSlots.forEach(slot => {
                    if (grid[slot.day] && grid[slot.day][slot.time_slot]) {
                        grid[slot.day][slot.time_slot].push(slot);
                    }
                });

                let tableHtml = '<table class="table table-bordered timetable-table"><thead><tr><th>Time</th>';
                dayLabels.forEach(day => tableHtml += `<th>${day}</th>`);
                tableHtml += '</tr></thead><tbody>';
                timeSlots.forEach(ts => {
                    tableHtml += `<tr><td class="time-slot">${ts}</td>`;
                    daysOrder.forEach(day => {
                        const slotsCell = grid[day][ts];
                        if (slotsCell.length) {
                            let cellHtml = '';
                            slotsCell.forEach(slot => {
                                cellHtml += `
                                    <div class="slot-item" onclick="window.showClassDetails('${slot.slot_id}')">
                                        <div class="unit-code">${this.escapeHtml(slot.unit_code)}</div>
                                        <div class="venue">${this.escapeHtml(slot.venue_name)}</div>
                                    </div>
                                `;
                            });
                            tableHtml += `<td class="slot-cell">${cellHtml}</td>`;
                        } else {
                            tableHtml += '<td class="empty-slot">—</td>';
                        }
                    });
                    tableHtml += '</tr>';
                });
                tableHtml += '</tbody></table>';
                document.getElementById('timetableContent').innerHTML = tableHtml;
            };

            const renderDayView = () => {
                const slots = [];
                for (const [day, daySlots] of Object.entries(slotsByDay)) {
                    daySlots.forEach(slot => slots.push({ ...slot, day }));
                }
                const filteredSlots = slots.filter(s => (!s.week_number || s.week_number === this.currentTimetableWeek) && s.day === this.currentTimetableDay);
                filteredSlots.sort((a,b) => a.time_slot.localeCompare(b.time_slot));
                if (filteredSlots.length === 0) {
                    document.getElementById('timetableContent').innerHTML = '<div class="empty-state">No classes for this day.</div>';
                    return;
                }
                let html = '<div class="day-schedule">';
                filteredSlots.forEach(slot => {
                    html += `
                        <div class="day-slot-item" onclick="window.showClassDetails('${slot.slot_id}')">
                            <div class="slot-time">${slot.time_slot}</div>
                            <div class="slot-details">
                                <strong>${this.escapeHtml(slot.unit_code)} – ${this.escapeHtml(slot.unit_name)}</strong><br>
                                ${this.escapeHtml(slot.venue_name)}<br>
                                ${this.escapeHtml(slot.lecturer_name)}
                            </div>
                        </div>
                    `;
                });
                html += '</div>';
                document.getElementById('timetableContent').innerHTML = html;
            };

            const weekViewBtn = document.getElementById('weekViewBtn');
            const dayViewBtn = document.getElementById('dayViewBtn');
            let currentView = 'week';

            const setView = (view) => {
                currentView = view;
                if (view === 'week') {
                    weekViewBtn.classList.add('active');
                    dayViewBtn.classList.remove('active');
                    daySelector.style.display = 'none';
                    renderWeekView();
                } else {
                    dayViewBtn.classList.add('active');
                    weekViewBtn.classList.remove('active');
                    daySelector.style.display = 'inline-flex';
                    const activeDayBtn = document.querySelector(`.day-btn[data-day="${this.currentTimetableDay}"]`);
                    if (activeDayBtn) activeDayBtn.classList.add('active');
                    renderDayView();
                }
            };

            weekViewBtn.addEventListener('click', () => setView('week'));
            dayViewBtn.addEventListener('click', () => setView('day'));

            const prevBtn = document.getElementById('prevWeekBtn');
            const nextBtn = document.getElementById('nextWeekBtn');
            const weekDisplay = document.getElementById('weekDisplay');

            prevBtn.addEventListener('click', () => {
                if (currentView === 'week') {
                    if (this.currentTimetableWeek > 1) {
                        this.currentTimetableWeek--;
                        weekDisplay.textContent = `Week ${this.currentTimetableWeek}`;
                        renderWeekView();
                    }
                } else {
                    const idx = this.daysOfWeek.indexOf(this.currentTimetableDay);
                    if (idx > 0) {
                        this.currentTimetableDay = this.daysOfWeek[idx - 1];
                        document.querySelectorAll('.day-btn').forEach(btn => {
                            if (btn.dataset.day === this.currentTimetableDay) btn.classList.add('active');
                            else btn.classList.remove('active');
                        });
                        renderDayView();
                    }
                }
            });

            nextBtn.addEventListener('click', () => {
                if (currentView === 'week') {
                    if (this.currentTimetableWeek < this.totalWeeks) {
                        this.currentTimetableWeek++;
                        weekDisplay.textContent = `Week ${this.currentTimetableWeek}`;
                        renderWeekView();
                    }
                } else {
                    const idx = this.daysOfWeek.indexOf(this.currentTimetableDay);
                    if (idx < this.daysOfWeek.length - 1) {
                        this.currentTimetableDay = this.daysOfWeek[idx + 1];
                        document.querySelectorAll('.day-btn').forEach(btn => {
                            if (btn.dataset.day === this.currentTimetableDay) btn.classList.add('active');
                            else btn.classList.remove('active');
                        });
                        renderDayView();
                    }
                }
            });

            setView('week');
        } else {
            const timetables = Array.isArray(data) ? data : (data.results || []);
            let html = '<div class="timetable-list row">';
            if (timetables.length) {
                timetables.forEach(tt => {
                    html += `
                        <div class="col-md-4 mb-3">
                            <div class="card h-100">
                                <div class="card-body">
                                    <h5 class="card-title">${this.escapeHtml(tt.name)}</h5>
                                    <p class="card-text">${tt.semester} – ${tt.academic_year}<br>School: ${this.escapeHtml(tt.school?.name || 'N/A')}<br>Status: ${tt.status}</p>
                                    <a href="/timetable/${tt.id}/" class="btn btn-sm btn-primary">View</a>
                                </div>
                            </div>
                        </div>
                    `;
                });
            } else {
                html += '<p>No timetables available.</p>';
            }
            html += '</div>';
            container.innerHTML = html;
        }
    }

    async loadWorkload() {
        const container = document.getElementById('workloadTable');
        if (!container) return;

        let url = `/api/hod/workload/`;
        if (this.departmentId) url += `?department_id=${this.departmentId}`;
        const data = await this.safeFetch(url);
        if (!data || !data.length) {
            container.innerHTML = '<tr><td colspan="5" class="text-center">No workload data</td></tr>';
            return;
        }

        container.innerHTML = data.map(l => `
            <tr>
                <td>${this.escapeHtml(l.lecturer_name)}</td>
                <td>${l.units}</td>
                <td>${l.weekly_hours}</td>
                <td>${l.workload_percentage}%</td>
                <td><span class="badge ${l.status === 'High' ? 'bg-danger' : l.status === 'Light' ? 'bg-info' : 'bg-success'}">${l.status}</span></td>
            </tr>
        `).join('');
    }

    async loadTimetableRequests() {
        const container = document.querySelector('#requests .requests-container');
        if (!container) return;

        let url = `/api/hod/timetable-requests/`;
        if (this.departmentId) url += `?department_id=${this.departmentId}`;
        const data = await this.safeFetch(url);
        if (!data || !data.length) {
            container.innerHTML = '<div class="empty-state">No pending requests</div>';
            return;
        }

        let html = '<table class="table"><thead><tr><th>Type</th><th>Reason</th><th>Status</th><th>Priority</th><th>Date</th></tr></thead><tbody>';
        data.forEach(req => {
            html += `
                <tr>
                    <td>${this.escapeHtml(req.request_type)}</td>
                    <td>${this.escapeHtml(req.reason)}</td>
                    <td>${this.escapeHtml(req.status)}</td>
                    <td>${this.escapeHtml(req.priority)}</td>
                    <td>${req.created_at ? new Date(req.created_at).toLocaleDateString() : ''}</td>
                </tr>
            `;
        });
        html += '</tbody></table>';
        container.innerHTML = html;
    }

    async loadTimetableOverview() {
        const container = document.getElementById('timetableMiniView');
        if (!container) return;

        let url = `/api/hod/timetable-overview/`;
        if (this.departmentId) url += `?department_id=${this.departmentId}`;
        const data = await this.safeFetch(url);
        if (!data || !data.upcoming_classes || !data.upcoming_classes.length) {
            container.innerHTML = '<div class="empty-state">No upcoming classes</div>';
            return;
        }

        container.innerHTML = data.upcoming_classes.map(c => `
            <div class="class-time">${c.time} – ${c.unit}</div>
        `).join('');
    }

    async loadDepartments() {
        const container = document.getElementById('departmentsTable') || document.querySelector('.departments-container');
        if (!container) return;

        const data = await this.safeFetch('/api/deans/departments/');
        if (!data || !data.length) {
            container.innerHTML = '<div class="empty-state">No departments found</div>';
            return;
        }

        let html = '<table class="table"><thead><tr><th>Department</th><th>Code</th><th>School</th><th>HOD</th><th>Actions</th></tr></thead><tbody>';
        data.forEach(dept => {
            html += `
                <tr>
                    <td>${this.escapeHtml(dept.name)}</td>
                    <td>${this.escapeHtml(dept.code)}</td>
                    <td>${this.escapeHtml(dept.school?.name || 'N/A')}</td>
                    <td>${this.escapeHtml(dept.hod?.full_name || 'Not assigned')}</td>
                    <td><button class="btn btn-sm btn-info" onclick="window.location.href='/departments/${dept.id}/timetable/'">Timetable</button></td>
                </tr>
            `;
        });
        html += '</tbody></table>';
        container.innerHTML = html;
    }

    async loadSchoolTimetables() {
        const container = document.getElementById('schoolTimetables') || document.querySelector('.timetables-container');
        if (!container) return;

        let endpoint = (this.role === 'dean') ? '/api/deans/timetables/' : '/api/timetables/';
        const data = await this.safeFetch(endpoint);
        if (!data || !data.length) {
            container.innerHTML = '<div class="empty-state">No timetables found</div>';
            return;
        }

        let html = '<div class="row">';
        data.forEach(tt => {
            html += `
                <div class="col-md-4 mb-3">
                    <div class="card h-100">
                        <div class="card-body">
                            <h5 class="card-title">${this.escapeHtml(tt.name)}</h5>
                            <p>${tt.semester} – ${tt.academic_year}</p>
                            <p>School: ${this.escapeHtml(tt.school?.name || 'N/A')}<br>Status: ${tt.status}</p>
                            <a href="/timetable/${tt.id}/" class="btn btn-sm btn-primary">View</a>
                        </div>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        container.innerHTML = html;
    }

    async loadUniversityTimetablerData() {
        const container = document.getElementById('timetableRequests');
        if (container) {
            const data = await this.safeFetch('/api/university-timetabler/dashboard/');
            if (data && data.timetable_requests !== undefined) {
                const el = document.getElementById('timetableRequestsCount');
                if (el) el.textContent = data.timetable_requests;
            }
        }
    }

    async loadDepartmentsForUniversity() {
        const container = document.getElementById('departmentsTable') || document.querySelector('.departments-container');
        if (!container) return;

        const data = await this.safeFetch('/api/departments/');
        if (!data || !data.length) {
            container.innerHTML = '<div class="empty-state">No departments found</div>';
            return;
        }

        let html = '<table class="table"><thead><tr><th>Department</th><th>Code</th><th>School</th><th>HOD</th><th>Actions</th></tr></thead><tbody>';
        data.forEach(dept => {
            html += `
                <tr>
                    <td>${this.escapeHtml(dept.name)}</td>
                    <td>${this.escapeHtml(dept.code)}</td>
                    <td>${this.escapeHtml(dept.school?.name || 'N/A')}</td>
                    <td>${this.escapeHtml(dept.hod?.full_name || 'Not assigned')}</td>
                    <td><button class="btn btn-sm btn-info" onclick="window.location.href='/departments/${dept.id}/timetable/'">Timetable</button></td>
                </tr>
            `;
        });
        html += '</tbody></table>';
        container.innerHTML = html;
    }

    async loadTeachingUnits() {
        const container = document.getElementById('teachingUnits');
        if (!container) return;

        const data = await this.safeFetch('/api/lecturer/units/');
        if (!data || !data.length) {
            container.innerHTML = '<div class="empty-state">No teaching units assigned</div>';
            return;
        }

        let html = '<div class="row">';
        data.forEach(unit => {
            html += `
                <div class="col-md-6 col-lg-4 mb-3">
                    <div class="card h-100 unit-card">
                        <div class="card-body">
                            <h5 class="card-title">${this.escapeHtml(unit.code)} – ${this.escapeHtml(unit.name)}</h5>
                            <p>Students: ${unit.students_count}<br>Weekly Hours: ${unit.weekly_hours}</p>
                            <button class="btn btn-sm btn-outline-primary" onclick="window.location.href='/materials/?unit=${unit.id}'">Materials</button>
                            <button class="btn btn-sm btn-outline-success" onclick="window.location.href='/attendance/?unit=${unit.id}'">Attendance</button>
                        </div>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        container.innerHTML = html;
    }

    async loadEnrolledUnits() {
        const container = document.getElementById('unitsTable');
        if (!container) return;

        const data = await this.safeFetch('/api/student/units/');
        if (!data || !data.length) {
            container.innerHTML = '<tr><td colspan="6" class="text-center">No units enrolled</td></tr>';
            return;
        }

        container.innerHTML = data.map(unit => `
            <tr>
                <td>${this.escapeHtml(unit.code)}</td>
                <td>${this.escapeHtml(unit.name)}</td>
                <td>${this.escapeHtml(unit.lecturer || '—')}</td>
                <td>${this.escapeHtml(unit.schedule || '—')}</td>
                <td>${this.escapeHtml(unit.venue || '—')}</td>
                <td><span class="badge ${unit.attendance_percentage >= 85 ? 'bg-success' : unit.attendance_percentage >= 70 ? 'bg-info' : unit.attendance_percentage >= 50 ? 'bg-warning' : 'bg-danger'}">${unit.attendance_percentage || 0}%</span></td>
            </tr>
        `).join('');
    }

    async loadNotices() {
        const container = document.getElementById('recentNotices');
        if (!container) return;

        const data = await this.safeFetch('/api/notices/');
        if (!data || !data.length) {
            container.innerHTML = '<div class="empty-state">No notices</div>';
            return;
        }

        container.innerHTML = data.slice(0, 3).map(notice => `
            <div class="notice-item">
                <h5>${this.escapeHtml(notice.title)}</h5>
                <p>${this.escapeHtml(notice.content)}</p>
                <small>${new Date(notice.created_at).toLocaleString()}</small>
            </div>
        `).join('');
    }

    async loadAnnouncements() {
        const container = document.getElementById('recentAnnouncements');
        if (!container) return;

        const data = await this.safeFetch('/api/announcements/');
        if (!data || !data.length) {
            container.innerHTML = '<div class="empty-state">No announcements</div>';
            return;
        }

        container.innerHTML = data.slice(0, 3).map(ann => `
            <div class="announcement-item">
                <h5>${this.escapeHtml(ann.title)}</h5>
                <p>${this.escapeHtml(ann.message)}</p>
                <small>${new Date(ann.created_at).toLocaleString()}</small>
            </div>
        `).join('');
    }

    async loadGrades() {
        const container = document.getElementById('gradesTableBody') || document.querySelector('.grades-container');
        if (!container) return;

        const data = await this.safeFetch('/api/student/grades/');
        if (!data || !data.length) {
            container.innerHTML = '<tr><td colspan="7" class="text-center">No grades available</td></tr>';
            return;
        }

        container.innerHTML = data.map(g => `
            <tr>
                <td>${this.escapeHtml(g.unit_code)}</td>
                <td>${this.escapeHtml(g.unit_name)}</td>
                <td>${g.cat1 || ''}</td>
                <td>${g.cat2 || ''}</td>
                <td>${g.exam || ''}</td>
                <td><strong>${g.total || ''}</strong></td>
                <td>${g.grade || ''}</td>
            </tr>
        `).join('');
    }

    async loadExams() {
        const container = document.getElementById('examsTableBody') || document.querySelector('.exams-container');
        if (!container) return;

        const data = await this.safeFetch('/api/student/exams/');
        if (!data || !data.length) {
            container.innerHTML = '<tr><td colspan="6" class="text-center">No exams scheduled</td></tr>';
            return;
        }

        container.innerHTML = data.map(e => `
            <tr>
                <td>${this.escapeHtml(e.unit_code)}</td>
                <td>${this.escapeHtml(e.unit_name)}</td>
                <td>${new Date(e.date).toLocaleDateString()}</td>
                <td>${e.time}</td>
                <td>${this.escapeHtml(e.venue)}</td>
                <td>${e.duration}</td>
            </tr>
        `).join('');
    }

    async loadAttendance() {
        const container = document.getElementById('attendanceTableBody') || document.querySelector('.attendance-container');
        if (!container) return;

        const unitId = new URLSearchParams(window.location.search).get('unit');
        let url = '/api/student/attendance/';
        if (unitId) url += `?unit=${unitId}`;
        const data = await this.safeFetch(url);
        if (!data || !data.length) {
            container.innerHTML = '<tr><td colspan="4" class="text-center">No attendance records</td></tr>';
            return;
        }

        container.innerHTML = data.map(a => `
            <tr>
                <td>${this.escapeHtml(a.unit_code)}</td>
                <td>${this.escapeHtml(a.unit_name)}</td>
                <td>${new Date(a.date).toLocaleDateString()}</td>
                <td><span class="badge ${a.status === 'present' ? 'bg-success' : a.status === 'late' ? 'bg-warning' : 'bg-danger'}">${a.status}</span></td>
                <td>${a.remark || ''}</td>
            </tr>
        `).join('');
    }

    async loadMaterials() {
        const container = document.getElementById('materialsList') || document.querySelector('.materials-container');
        if (!container) return;

        const unitId = new URLSearchParams(window.location.search).get('unit');
        let url = '/api/materials/';
        if (unitId) url += `?unit=${unitId}`;
        const data = await this.safeFetch(url);
        if (!data || !data.length) {
            container.innerHTML = '<div class="alert alert-info">No materials available</div>';
            return;
        }

        container.innerHTML = data.map(m => `
            <div class="material-item">
                <h5>${this.escapeHtml(m.title)}</h5>
                <p>${this.escapeHtml(m.description || '')}</p>
                <div class="material-meta">
                    <span class="badge bg-info">${m.type}</span>
                    <span>Unit: ${m.unit_code}</span>
                </div>
                <a href="${m.file_url}" target="_blank" class="btn btn-sm btn-primary">Download</a>
            </div>
        `).join('');
    }

    loadAcademicProgress() {
        const ctx = document.getElementById('progressChart');
        if (!ctx || typeof Chart === 'undefined') return;
        if (this.charts.progressChart) this.charts.progressChart.destroy();
        this.charts.progressChart = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: ['Completed', 'Remaining'],
                datasets: [{
                    data: [this.stats.completed_credits || 0, (this.stats.total_credits || 0) - (this.stats.completed_credits || 0)],
                    backgroundColor: ['#28a745', '#6c757d']
                }]
            },
            options: { cutout: '70%', plugins: { legend: { display: false } } }
        });
    }

    updateWorkloadProgress() {
        const bar = document.getElementById('workloadBar');
        const hours = document.getElementById('workloadHours');
        if (bar && hours) {
            const current = this.stats.weekly_hours || 0;
            const max = 20;
            const percent = (current / max) * 100;
            bar.style.width = percent + '%';
            hours.textContent = `${current}/${max}`;
            if (percent <= 60) bar.style.backgroundColor = '#28a745';
            else if (percent <= 80) bar.style.backgroundColor = '#ffc107';
            else bar.style.backgroundColor = '#dc3545';
        }
    }

    async loadSchoolStats() {}

    async loadSystemHealth() {
        const container = document.querySelector('.health-metrics');
        if (!container) return;
        container.innerHTML = `
            <div class="metric"><span>CPU</span> <strong>35%</strong></div>
            <div class="metric"><span>Memory</span> <strong>42%</strong></div>
            <div class="metric"><span>Disk</span> <strong>28%</strong></div>
            <div class="metric"><span>Uptime</span> <strong>12d</strong></div>
        `;
    }

    async loadPendingApprovals() {
        const container = document.getElementById('pendingApprovals');
        if (!container) return;
        container.innerHTML = `
            <div class="pending-item d-flex justify-content-between">
                <span>New Lecturers (3)</span>
                <button class="btn btn-sm btn-primary">Review</button>
            </div>
            <div class="pending-item d-flex justify-content-between">
                <span>Venue Changes (2)</span>
                <button class="btn btn-sm btn-warning">View</button>
            </div>
        `;
    }

    useMockStats() {
        const mock = {
            admin: { total_users: 1250, lecturers: 48, students: 1120, total_venues: 32 },
            hod: { lecturers: 15, students: 320, courses: 8, pending_requests: 3 },
            dean: { departments: 5, lecturers: 35, students: 850, timetables: 2 },
            university_timetabler: { schools: 7, departments: 25, lecturers: 150, students: 4500, timetables: 8, timetable_requests: 5 },
            lecturer: { units: 4, students: 85, weekly_hours: 12, upcoming_classes: 3 },
            student: { units: 6, attendance_rate: '85%', weekly_classes: 12, upcoming_exams: 3, total_credits: 18, completed_credits: 12, gpa: '3.2' }
        };
        this.updateStatsCards(mock[this.role] || {});
    }

    formatTimeAgo(timestamp) {
        const date = new Date(timestamp);
        const now = new Date();
        const diff = now - date;
        if (diff < 60000) return 'Just now';
        if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
        if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`;
        return date.toLocaleDateString();
    }

    initCharts() {}

    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// ============================================
// Global helpers – safe, no conflict
// ============================================

if (typeof window.showToast !== 'function') {
    window.showToast = function(message, type = 'info') {
        const container = document.getElementById('toastContainer');
        if (container) {
            const toast = document.createElement('div');
            toast.className = `toast toast-${type}`;
            toast.innerHTML = `
                <div class="toast-body">${message}</div>
                <button type="button" class="btn-close" onclick="this.parentElement.remove()"></button>
            `;
            container.appendChild(toast);
            setTimeout(() => toast.remove(), 5000);
        } else {
            alert(`[${type.toUpperCase()}] ${message}`);
        }
    };
}

// Only define showClassDetails if not already defined (e.g., by timetable.js)
if (typeof window.showClassDetails !== 'function') {
    window.showClassDetails = async function(slotId) {
        let authFetch;
        if (typeof authManager !== 'undefined' && authManager.authenticatedFetch) {
            authFetch = authManager.authenticatedFetch;
        } else {
            const token = localStorage.getItem('access_token');
            if (!token) {
                window.showToast('Authentication required', 'danger');
                return;
            }
            authFetch = async (url) => fetch(url, { headers: { 'Authorization': `Bearer ${token}` } });
        }
        try {
            const response = await authFetch(`/api/timetable-slots/${slotId}/`);
            if (!response.ok) throw new Error('Failed to fetch class details');
            const slot = await response.json();
            const modal = document.getElementById('classDetailsModal');
            if (!modal) {
                window.showToast(`${slot.unit_code}: ${slot.unit_name}\nLecturer: ${slot.lecturer_name}\nTime: ${slot.day} ${slot.time_slot}\nVenue: ${slot.venue_name}`, 'info');
                return;
            }
            const titleEl = modal.querySelector('.modal-title');
            const bodyEl = modal.querySelector('.modal-body');
            if (titleEl) titleEl.textContent = `${slot.unit_code} – ${slot.unit_name}`;
            if (bodyEl) {
                bodyEl.innerHTML = `
                    <p><strong>Lecturer:</strong> ${slot.lecturer_name}</p>
                    <p><strong>Time:</strong> ${slot.day} ${slot.time_slot}</p>
                    <p><strong>Venue:</strong> ${slot.venue_name}</p>
                    <p><strong>Topic:</strong> ${slot.topic || 'To be announced'}</p>
                `;
            }
            modal.style.display = 'block';
            document.body.style.overflow = 'hidden';

            const closeModal = () => {
                modal.style.display = 'none';
                document.body.style.overflow = '';
            };
            const closeBtn = modal.querySelector('.close-modal, .btn-close');
            if (closeBtn) closeBtn.addEventListener('click', closeModal);
            modal.querySelector('.modal-overlay')?.addEventListener('click', closeModal);
        } catch (error) {
            console.error('Error fetching class details:', error);
            window.showToast('Could not load class details', 'danger');
        }
    };
}

if (typeof window.closeModal !== 'function') {
    window.closeModal = function(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.style.display = 'none';
            document.body.style.overflow = '';
        }
    };
}

// ============================================
// Initialize on page load
// ============================================
document.addEventListener('DOMContentLoaded', () => {
    let userRole = null;
    if (typeof authManager !== 'undefined' && authManager.getCurrentUser) {
        const user = authManager.getCurrentUser();
        if (user && user.role) userRole = user.role;
    }
    if (!userRole) userRole = localStorage.getItem('user_role');
    if (!userRole) {
        window.location.href = '/login/';
        return;
    }

    const manager = new DashboardManager(userRole);
    if (document.querySelector('.dashboard')) {
        manager.initialize();
        window.dashboardManager = manager;
    } else {
        manager.initPage();
    }
});