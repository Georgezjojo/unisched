// ============================================
// Timetable View Manager (for detailed timetable pages)
// Updated to match backend API fields
// ============================================

// Fallback if authManager is missing
if (typeof authManager === 'undefined') {
    const token = localStorage.getItem('access_token');
    window.authManager = {
        token: token,
        authenticatedFetch: async (url, options = {}) => {
            const headers = { ...options.headers };
            if (token) {
                headers['Authorization'] = `Bearer ${token}`;
            }
            return fetch(url, { ...options, headers });
        }
    };
}

// Fallback showToast if not defined
if (typeof window.showToast !== 'function') {
    window.showToast = function(message, type) {
        console.log(`Toast [${type}]: ${message}`);
        alert(message);
    };
}

class TimetableViewManager {
    constructor() {
        this.currentView = 'week';          // 'day', 'week'
        this.currentWeek = this.getCurrentWeekNumber();   // 1–14 (academic week)
        this.currentDayIndex = 0;           // 0 = Monday, 4 = Friday
        this.daysOfWeek = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'];
        this.dayNames = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
        this.timeSlots = ['07:00-09:00', '09:00-11:00', '11:00-13:00', '13:00-15:00', '15:00-17:00', '17:00-19:00'];
        this.timetableData = [];
        this.container = document.getElementById('timetableContainer');
    }

    // Initialize timetable view
    async initialize() {
        if (!this.container) {
            console.warn('Timetable container not found – skipping initialization.');
            return;
        }
        await this.loadTimetableData();
        this.renderTimetable();
        this.setupEventListeners();
        this.setupFilters();
    }

    // Load timetable data from API
    async loadTimetableData() {
        try {
            const response = await authManager.authenticatedFetch('/api/timetables/slots/');
            if (!response.ok) throw new Error('Failed to load timetable');

            const data = await response.json();
            // The endpoint returns a paginated list; extract results
            this.timetableData = Array.isArray(data) ? data : (data.results || []);
            this.processTimetableData();
        } catch (error) {
            console.error('Error loading timetable:', error);
            showToast('Failed to load timetable data', 'danger');
        }
    }

    // Group timetable slots by day and time slot for quick access
    processTimetableData() {
        // Create a 2D lookup: days × timeSlots
        this.slotLookup = {};
        this.daysOfWeek.forEach(day => {
            this.slotLookup[day] = {};
            this.timeSlots.forEach(slot => {
                this.slotLookup[day][slot] = [];
            });
        });

        this.timetableData.forEach(slot => {
            if (slot.week_number === this.currentWeek) {
                const day = slot.day;
                const time = slot.time_slot;
                if (this.slotLookup[day] && this.slotLookup[day][time]) {
                    this.slotLookup[day][time].push(slot);
                }
            }
        });
    }

    // Render the appropriate view
    renderTimetable() {
        if (!this.container) return;

        this.container.innerHTML = '';

        if (this.timetableData.length === 0) {
            this.container.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">📅</div>
                    <h3>No timetable data available</h3>
                    <p>Try selecting a different week or check if timetables have been generated.</p>
                </div>
            `;
            return;
        }

        if (this.currentView === 'day') {
            this.renderDayView();
        } else if (this.currentView === 'week') {
            this.renderWeekView();
        }

        this.updateTimetableStats();
    }

    // Render day view (single selected day)
    renderDayView() {
        const selectedDay = this.daysOfWeek[this.currentDayIndex];
        const dayName = this.dayNames[this.currentDayIndex];
        const html = `
            <div class="timetable-header d-flex justify-content-between align-items-center mb-3">
                <h5 class="mb-0">${dayName}</h5>
                <div class="btn-group">
                    <button class="btn btn-sm btn-outline-secondary" id="prevDayBtn">
                        <i class="fas fa-chevron-left"></i> Previous Day
                    </button>
                    <button class="btn btn-sm btn-outline-primary" id="currentDayBtn">
                        Today
                    </button>
                    <button class="btn btn-sm btn-outline-secondary" id="nextDayBtn">
                        Next Day <i class="fas fa-chevron-right"></i>
                    </button>
                </div>
            </div>
            <div class="timetable-grid" style="display: grid; grid-template-columns: 120px 1fr; gap: 1px; background: var(--border-color); border-radius: var(--border-radius); overflow: hidden;">
                <div class="time-column bg-light p-2">
                    ${this.generateTimeSlots()}
                </div>
                <div class="day-column p-2">
                    <div class="day-header fw-bold text-center p-2" style="background: var(--primary); color: white;">
                        <div>${dayName}</div>
                        <div class="small">Week ${this.currentWeek}</div>
                    </div>
                    ${this.generateDaySlots(selectedDay)}
                </div>
            </div>
        `;
        this.container.innerHTML = html;

        // Attach day navigation events after rendering
        const prevDayBtn = document.getElementById('prevDayBtn');
        const nextDayBtn = document.getElementById('nextDayBtn');
        const todayBtn = document.getElementById('currentDayBtn');
        if (prevDayBtn) prevDayBtn.addEventListener('click', () => this.previousDay());
        if (nextDayBtn) nextDayBtn.addEventListener('click', () => this.nextDay());
        if (todayBtn) todayBtn.addEventListener('click', () => this.goToToday());
    }

    // Render week view (Monday–Friday)
    renderWeekView() {
        const html = `
            <div class="timetable-header d-flex justify-content-between align-items-center mb-3">
                <h5 class="mb-0">Week ${this.currentWeek}</h5>
                <div class="btn-group">
                    <button class="btn btn-sm btn-outline-secondary" id="prevWeekBtn">
                        <i class="fas fa-chevron-left"></i> Previous Week
                    </button>
                    <button class="btn btn-sm btn-outline-primary" id="currentWeekBtn">
                        Current Week
                    </button>
                    <button class="btn btn-sm btn-outline-secondary" id="nextWeekBtn">
                        Next Week <i class="fas fa-chevron-right"></i>
                    </button>
                </div>
            </div>
            <div class="timetable-grid" style="display: grid; grid-template-columns: 120px repeat(5, 1fr); gap: 1px; background: var(--border-color); border-radius: var(--border-radius); overflow: hidden;">
                <div class="time-column bg-light p-2">
                    ${this.generateTimeSlots()}
                </div>
                ${this.daysOfWeek.map((day, idx) => `
                    <div class="day-column p-2">
                        <div class="day-header fw-bold text-center p-2" style="background: var(--primary); color: white;">
                            <div>${this.dayNames[idx]}</div>
                        </div>
                        ${this.generateDaySlots(day)}
                    </div>
                `).join('')}
            </div>
        `;
        this.container.innerHTML = html;

        // Attach week navigation events
        const prevWeekBtn = document.getElementById('prevWeekBtn');
        const nextWeekBtn = document.getElementById('nextWeekBtn');
        const currentWeekBtn = document.getElementById('currentWeekBtn');
        if (prevWeekBtn) prevWeekBtn.addEventListener('click', () => this.previousWeek());
        if (nextWeekBtn) nextWeekBtn.addEventListener('click', () => this.nextWeek());
        if (currentWeekBtn) currentWeekBtn.addEventListener('click', () => this.goToCurrentWeek());
    }

    // Generate time slot labels
    generateTimeSlots() {
        return this.timeSlots.map(slot => {
            const display = slot.replace('-', ' – ');
            return `<div class="time-slot p-2 border-bottom" style="height: 100px;">${display}</div>`;
        }).join('');
    }

    // Generate slots for a given day
    generateDaySlots(day) {
        let html = '';
        this.timeSlots.forEach(timeSlot => {
            const slots = this.slotLookup[day]?.[timeSlot] || [];
            html += `
                <div class="timetable-slot p-1 border-bottom" style="height: 100px;" data-day="${day}" data-time="${timeSlot}">
                    ${this.generateSlotContent(slots)}
                </div>
            `;
        });
        return html;
    }

    // Generate content inside a single slot (may have multiple classes)
    generateSlotContent(slots) {
        if (slots.length === 0) return '';

        // For simplicity, show first slot (you could adapt to show multiple)
        const slot = slots[0];
        return `
            <div class="slot-content p-2 mb-1 rounded-2" style="background: rgba(67,97,238,0.1); border-left: 4px solid var(--primary); cursor: pointer;"
                 onclick="timetableManager.showClassDetails('${slot.slot_id}')">
                <div class="small fw-bold text-primary">${this.escapeHtml(slot.unit_code)} <span class="badge bg-light text-dark">${slot.is_cat ? 'CAT' : (slot.is_exam ? 'Exam' : 'Class')}</span></div>
                <div class="small">${this.escapeHtml(slot.unit_name)}</div>
                <div class="small text-muted">
                    <i class="fas fa-user me-1"></i>${this.escapeHtml(slot.lecturer_name)}
                    <i class="fas fa-map-marker-alt ms-2 me-1"></i>${this.escapeHtml(slot.venue_name)}
                </div>
                <div class="small text-muted">
                    ${this.escapeHtml(slot.time_slot)}
                </div>
                ${slot.topic ? `<div class="small text-muted mt-1"><i class="fas fa-book-open me-1"></i>${this.escapeHtml(slot.topic)}</div>` : ''}
            </div>
        `;
    }

    // Setup event listeners for view switcher, week selector, export buttons
    setupEventListeners() {
        const viewSwitcher = document.getElementById('viewSwitcher');
        if (viewSwitcher) {
            viewSwitcher.addEventListener('change', (e) => {
                this.currentView = e.target.value;
                this.renderTimetable();
            });
        }

        const weekSelector = document.getElementById('weekSelector');
        if (weekSelector) {
            weekSelector.value = this.currentWeek;
            weekSelector.addEventListener('change', (e) => {
                this.currentWeek = parseInt(e.target.value, 10);
                this.processTimetableData();
                this.renderTimetable();
            });
        }

        const exportPdf = document.getElementById('exportPdfBtn');
        if (exportPdf) {
            exportPdf.addEventListener('click', () => this.exportTimetable('pdf'));
        }

        const exportExcel = document.getElementById('exportExcelBtn');
        if (exportExcel) {
            exportExcel.addEventListener('click', () => this.exportTimetable('excel'));
        }

        const printBtn = document.getElementById('printTimetableBtn');
        if (printBtn) {
            printBtn.addEventListener('click', () => this.printTimetable());
        }
    }

    // Setup filter dropdowns and load options
    async setupFilters() {
        await this.loadFilterOptions();

        document.querySelectorAll('.timetable-filter').forEach(input => {
            input.addEventListener('change', (e) => {
                this.applyFilters();
            });
        });

        const clearBtn = document.getElementById('clearFiltersBtn');
        if (clearBtn) {
            clearBtn.addEventListener('click', () => this.clearFilters());
        }
    }

    async loadFilterOptions() {
        try {
            const schoolsRes = await authManager.authenticatedFetch('/api/schools/');
            if (schoolsRes.ok) {
                const data = await schoolsRes.json();
                const schools = data.results || data;
                this.populateFilter('school', schools);
            }

            const schoolFilter = document.querySelector('select[name="school"]');
            if (schoolFilter && schoolFilter.value) {
                const deptRes = await authManager.authenticatedFetch(`/api/schools/${schoolFilter.value}/departments/`);
                if (deptRes.ok) {
                    const data = await deptRes.json();
                    const depts = data.results || data;
                    this.populateFilter('department', depts);
                }
            }

            const deptFilter = document.querySelector('select[name="department"]');
            if (deptFilter && deptFilter.value) {
                const courseRes = await authManager.authenticatedFetch(`/api/departments/${deptFilter.value}/courses/`);
                if (courseRes.ok) {
                    const data = await courseRes.json();
                    const courses = data.results || data;
                    this.populateFilter('course', courses);
                }
            }

            const lecturersRes = await authManager.authenticatedFetch('/api/lecturers/');
            if (lecturersRes.ok) {
                const data = await lecturersRes.json();
                const lecturers = data.results || data;
                this.populateFilter('lecturer', lecturers);
            }

            const venuesRes = await authManager.authenticatedFetch('/api/venues/');
            if (venuesRes.ok) {
                const data = await venuesRes.json();
                const venues = data.results || data;
                this.populateFilter('venue', venues);
            }
        } catch (error) {
            console.error('Error loading filter options:', error);
        }
    }

    populateFilter(filterName, items) {
        const select = document.querySelector(`select[name="${filterName}"]`);
        if (!select) return;
        while (select.options.length > 1) select.remove(1);
        items.forEach(item => {
            const option = document.createElement('option');
            option.value = item.id;
            let displayName = item.name;
            if (!displayName && item.first_name && item.last_name) {
                displayName = `${item.first_name} ${item.last_name}`;
            } else if (item.user && item.user.first_name && item.user.last_name) {
                displayName = `${item.user.first_name} ${item.user.last_name}`;
            } else if (item.user && item.user.username) {
                displayName = item.user.username;
            } else {
                displayName = item.name || item.code || 'Unknown';
            }
            option.textContent = displayName;
            select.appendChild(option);
        });
    }

    applyFilters() {
        const filters = {};
        document.querySelectorAll('.timetable-filter').forEach(input => {
            const value = input.value;
            if (value) filters[input.name] = value;
        });

        // Client-side filtering: only filter on fields that exist in the slot objects
        let filteredData = this.timetableData.filter(slot => {
            if (filters.unit_code && slot.unit_code !== filters.unit_code) return false;
            if (filters.lecturer && slot.lecturer_name !== filters.lecturer) return false;
            if (filters.venue && slot.venue_name !== filters.venue) return false;
            // For school/department/course, we don't have direct fields, so skip if they are set
            return true;
        });

        this.timetableData = filteredData;
        this.processTimetableData();
        this.renderTimetable();
        showToast('Filters applied', 'info');
    }

    clearFilters() {
        document.querySelectorAll('.timetable-filter').forEach(select => {
            select.value = '';
        });
        this.loadTimetableData().then(() => this.renderTimetable());
        showToast('Filters cleared', 'info');
    }

    updateTimetableStats() {
        const data = this.timetableData;
        const totalSlots = data.length;
        const totalUnits = new Set(data.map(s => s.unit_code)).size;
        const totalLecturers = new Set(data.map(s => s.lecturer_name)).size;
        const totalVenues = new Set(data.map(s => s.venue_name)).size;
        
        const stats = {
            total_slots: totalSlots,
            total_units: totalUnits,
            total_lecturers: totalLecturers,
            total_venues: totalVenues
        };
        Object.keys(stats).forEach(stat => {
            const el = document.getElementById(`${stat}Stat`);
            if (el) el.textContent = stats[stat];
        });
    }

    // Export timetable (placeholder – backend export endpoint not available)
    async exportTimetable(format) {
        showToast(`Export as ${format.toUpperCase()} is not yet implemented`, 'info');
    }

    // Print timetable (opens a print-friendly view)
    printTimetable() {
        const printContent = this.container.cloneNode(true);
        printContent.querySelectorAll('.btn, .btn-group, .timetable-header .btn-group').forEach(el => el.remove());
        const win = window.open('', '_blank');
        win.document.write(`
            <!DOCTYPE html>
            <html>
            <head>
                <title>University Timetable – Week ${this.currentWeek}</title>
                <style>
                    body { font-family: 'Inter', sans-serif; margin: 2rem; }
                    .timetable-header { text-align: center; margin-bottom: 2rem; }
                    .timetable-grid { display: grid; grid-template-columns: 120px repeat(5, 1fr); gap: 1px; }
                    .time-column, .day-column { border: 1px solid #ccc; }
                    .day-header { background: #f0f0f0; font-weight: bold; padding: 0.5rem; }
                    .slot-content { background: #f8f9fa; border-left: 4px solid #0056b3; margin: 2px; padding: 0.25rem; }
                    .small { font-size: 0.8rem; }
                    @media print { .no-print { display: none; } }
                </style>
            </head>
            <body>
                <h1>University Timetable – Week ${this.currentWeek}</h1>
                <p>Generated on ${new Date().toLocaleDateString()}</p>
                ${printContent.outerHTML}
            </body>
            </html>
        `);
        win.document.close();
        win.focus();
        win.print();
    }

    // Show class details in a modal or toast
    showClassDetails(slotId) {
        const slot = this.timetableData.find(s => s.slot_id === slotId);
        if (!slot) return;

        const modal = document.getElementById('classDetailsModal');
        if (modal) {
            const title = modal.querySelector('.modal-title');
            const body = modal.querySelector('.modal-body');
            if (title) title.textContent = `${slot.unit_code} – ${slot.unit_name}`;
            if (body) {
                body.innerHTML = `
                    <p><strong>Lecturer:</strong> ${this.escapeHtml(slot.lecturer_name)}</p>
                    <p><strong>Time:</strong> ${slot.day} ${slot.time_slot}</p>
                    <p><strong>Venue:</strong> ${this.escapeHtml(slot.venue_name)}</p>
                    <p><strong>Type:</strong> ${slot.is_cat ? 'CAT' : (slot.is_exam ? 'Exam' : 'Class')}</p>
                    <p><strong>Topic:</strong> ${this.escapeHtml(slot.topic) || 'To be announced'}</p>
                `;
            }
            modal.style.display = 'block';
            document.body.style.overflow = 'hidden';
        } else {
            const msg = `${slot.unit_code}: ${slot.unit_name}\nLecturer: ${slot.lecturer_name}\nTime: ${slot.day} ${slot.time_slot}\nVenue: ${slot.venue_name}`;
            showToast(msg, 'info');
        }
    }

    // ==================== WEEK NAVIGATION ====================
    previousWeek() {
        if (this.currentWeek > 1) {
            this.currentWeek--;
            this.processTimetableData();
            this.renderTimetable();
            const weekSelector = document.getElementById('weekSelector');
            if (weekSelector) weekSelector.value = this.currentWeek;
        }
    }
    nextWeek() {
        if (this.currentWeek < 14) {
            this.currentWeek++;
            this.processTimetableData();
            this.renderTimetable();
            const weekSelector = document.getElementById('weekSelector');
            if (weekSelector) weekSelector.value = this.currentWeek;
        }
    }
    goToCurrentWeek() {
        this.currentWeek = this.getCurrentWeekNumber();
        this.processTimetableData();
        this.renderTimetable();
        const weekSelector = document.getElementById('weekSelector');
        if (weekSelector) weekSelector.value = this.currentWeek;
    }

    // ==================== DAY NAVIGATION ====================
    previousDay() {
        if (this.currentDayIndex > 0) {
            this.currentDayIndex--;
            this.renderTimetable();
        } else {
            showToast('Already at first day of the week', 'info');
        }
    }
    nextDay() {
        if (this.currentDayIndex < this.daysOfWeek.length - 1) {
            this.currentDayIndex++;
            this.renderTimetable();
        } else {
            showToast('Already at last day of the week', 'info');
        }
    }
    goToToday() {
        // For simplicity, set to Monday (or you could compute the actual weekday)
        this.currentDayIndex = 0;
        this.renderTimetable();
    }

    // ==================== UTILITIES ====================
    getCurrentWeekNumber() {
        // Simple approximation – assumes semester starts Jan 8th (adjust as needed)
        const now = new Date();
        const semesterStart = new Date(now.getFullYear(), 0, 8);
        if (now < semesterStart) {
            semesterStart.setFullYear(now.getFullYear() - 1);
        }
        const diffDays = Math.floor((now - semesterStart) / (1000 * 60 * 60 * 24));
        let week = Math.floor(diffDays / 7) + 1;
        return Math.min(14, Math.max(1, week));
    }

    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// ==================== INITIALISATION ====================
let timetableManager = null;

document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('timetableContainer')) {
        timetableManager = new TimetableViewManager();
        timetableManager.initialize();
        window.timetableManager = timetableManager;
    }
});