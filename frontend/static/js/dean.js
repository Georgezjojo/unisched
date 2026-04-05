// ============================================
// Dean Utilities – for standalone pages
// ============================================

console.log('dean.js loaded');

// ==================== HELPER (local, safe) ====================
function safeEscapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ==================== DASHBOARD FUNCTIONS ====================
// These functions are used by the Dean Dashboard standalone pages.

if (typeof window.loadDepartmentsList !== 'function') {
    window.loadDepartmentsList = async function() {
        const container = document.getElementById('departmentsList');
        if (!container) return;
        container.innerHTML = '<div class="spinner"></div>';
        try {
            if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
                throw new Error('Not authenticated');
            }
            const response = await authManager.authenticatedFetch('/api/deans/departments/');
            if (!response.ok) throw new Error('Failed to load departments');
            const data = await response.json();
            const departments = data.results || data;
            if (!departments.length) {
                container.innerHTML = '<div class="empty-state">No departments found</div>';
                return;
            }
            let html = '<table class="table"><thead><tr><th>#</th><th>Department</th><th>Code</th><th>HOD</th><th>Actions</th></tr></thead><tbody>';
            departments.forEach((dept, idx) => {
                let hodName = dept.hod_name || (dept.hod ? (dept.hod.full_name || dept.hod.email || 'Assigned') : 'Not assigned');
                html += `
                    <tr>
                        <td>${idx + 1}</td>
                        <td>${safeEscapeHtml(dept.name)}</td>
                        <td>${safeEscapeHtml(dept.code)}</td>
                        <td>${safeEscapeHtml(hodName)}</td>
                        <td><button class="btn btn-sm btn-outline-primary view-dept" data-id="${dept.id}"><i class="fas fa-eye"></i> View</button></td>
                    </tr>
                `;
            });
            html += '</tbody></table>';
            container.innerHTML = html;

            document.querySelectorAll('.view-dept').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    const deptId = btn.getAttribute('data-id');
                    window.showToast(`View details for department ${deptId} coming soon`, 'info');
                });
            });
        } catch (error) {
            console.error(error);
            container.innerHTML = '<div class="alert alert-danger">Error loading departments</div>';
            window.showToast('Failed to load departments', 'danger');
        }
    };
}

if (typeof window.loadSchoolTimetables !== 'function') {
    window.loadSchoolTimetables = async function() {
        const container = document.getElementById('timetablesList');
        if (!container) return;
        container.innerHTML = '<div class="spinner"></div>';
        const semester = document.getElementById('timetableSemester')?.value || '';
        let url = '/api/deans/timetables/';
        if (semester) url += '?semester=' + encodeURIComponent(semester);
        try {
            if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
                throw new Error('Not authenticated');
            }
            const response = await authManager.authenticatedFetch(url);
            if (!response.ok) throw new Error('Failed to load timetables');
            const data = await response.json();
            const timetables = data.results || data;
            if (!timetables.length) {
                container.innerHTML = '<div class="empty-state">No timetables found</div>';
                return;
            }
            let html = '<div class="row">';
            timetables.forEach(tt => {
                const statusClass = tt.status === 'published' ? 'success' : 'warning';
                const schoolName = tt.school_name || (tt.school ? tt.school.name : 'N/A');
                html += `
                    <div class="col-md-6 col-lg-4 mb-3">
                        <div class="card h-100">
                            <div class="card-body">
                                <h5 class="card-title">${safeEscapeHtml(tt.name)}</h5>
                                <p class="card-text">Semester ${tt.semester} – ${tt.academic_year}<br>
                                School: ${safeEscapeHtml(schoolName)}<br>
                                Status: <span class="badge bg-${statusClass}">${tt.status}</span></p>
                                <a href="/timetable/${tt.id}/" class="btn btn-sm btn-primary">View</a>
                            </div>
                        </div>
                    </div>
                `;
            });
            html += '</div>';
            container.innerHTML = html;
        } catch (error) {
            console.error(error);
            container.innerHTML = '<div class="alert alert-danger">Error loading timetables</div>';
            window.showToast('Failed to load timetables', 'danger');
        }
    };
}

if (typeof window.loadSchoolReports !== 'function') {
    window.loadSchoolReports = async function() {
        const container = document.getElementById('reportsList');
        if (!container) return;
        container.innerHTML = '<div class="spinner"></div>';
        try {
            if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
                throw new Error('Not authenticated');
            }
            const response = await authManager.authenticatedFetch('/api/deans/reports/');
            if (!response.ok) throw new Error('Failed to load reports');
            const data = await response.json();
            let html = `
                <div class="card mb-3">
                    <div class="card-header">
                        <h5>School: ${safeEscapeHtml(data.school)}</h5>
                    </div>
                    <div class="card-body">
                        <div class="row">
                            <div class="col-md-4 mb-2">
                                <div class="stat-card">
                                    <div class="stat-icon"><i class="fas fa-building"></i></div>
                                    <div class="stat-info">
                                        <h3>${data.total_departments || 0}</h3>
                                        <p>Departments</p>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-4 mb-2">
                                <div class="stat-card">
                                    <div class="stat-icon"><i class="fas fa-chalkboard-teacher"></i></div>
                                    <div class="stat-info">
                                        <h3>${data.total_lecturers || 0}</h3>
                                        <p>Lecturers</p>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-4 mb-2">
                                <div class="stat-card">
                                    <div class="stat-icon"><i class="fas fa-user-graduate"></i></div>
                                    <div class="stat-info">
                                        <h3>${data.total_students || 0}</h3>
                                        <p>Students</p>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-4 mb-2">
                                <div class="stat-card">
                                    <div class="stat-icon"><i class="fas fa-book"></i></div>
                                    <div class="stat-info">
                                        <h3>${data.total_units || 0}</h3>
                                        <p>Units</p>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-4 mb-2">
                                <div class="stat-card">
                                    <div class="stat-icon"><i class="fas fa-calendar-alt"></i></div>
                                    <div class="stat-info">
                                        <h3>${data.timetables || 0}</h3>
                                        <p>Timetables</p>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-4 mb-2">
                                <div class="stat-card">
                                    <div class="stat-icon"><i class="fas fa-check-circle"></i></div>
                                    <div class="stat-info">
                                        <h3>${data.published_timetables || 0}</h3>
                                        <p>Published</p>
                                    </div>
                                </div>
                            </div>
                        </div>
                        <div class="mt-3">
                            <p class="text-muted">Conflicts: ${data.conflicts || 0}</p>
                        </div>
                    </div>
                </div>
            `;
            container.innerHTML = html;
        } catch (error) {
            console.error(error);
            container.innerHTML = '<div class="alert alert-danger">Error loading reports</div>';
            window.showToast('Failed to load reports', 'danger');
        }
    };
}

if (typeof window.loadSettings !== 'function') {
    window.loadSettings = function() {
        const container = document.getElementById('settingsList');
        if (container) container.innerHTML = '<div class="empty-state">School settings coming soon</div>';
    };
}

// ==================== EXAM TIMETABLE GENERATION ====================
window.showExamGenerationModal = function() {
    const modal = document.getElementById('examGenerationModal');
    if (!modal) {
        console.warn('Exam generation modal not found in the template. Please add it.');
        window.showToast('Exam generation modal not available', 'danger');
        return;
    }

    const form = document.getElementById('examGenForm');
    if (form) form.reset();

    // Set default dates (next Monday as start date, +14 days as end)
    const today = new Date();
    const nextMonday = new Date(today);
    nextMonday.setDate(today.getDate() + ((1 + 7 - today.getDay()) % 7));
    const endDate = new Date(nextMonday);
    endDate.setDate(nextMonday.getDate() + 14);

    const startDateInput = document.getElementById('examGenStartDate');
    const endDateInput = document.getElementById('examGenEndDate');
    if (startDateInput) startDateInput.value = nextMonday.toISOString().split('T')[0];
    if (endDateInput) endDateInput.value = endDate.toISOString().split('T')[0];

    // Populate academic year dropdown
    const yearSelect = document.getElementById('examGenAcademicYear');
    if (yearSelect && yearSelect.options.length <= 1) {
        const currentYear = new Date().getFullYear();
        for (let y = 2025; y <= currentYear + 3; y++) {
            const option = document.createElement('option');
            option.value = y;
            option.textContent = `${y}/${y+1}`;
            yearSelect.appendChild(option);
        }
        yearSelect.value = currentYear >= 2025 ? currentYear : 2025;
    }

    // For dean, we only support school scope; disable/hide scope selection
    const scopeSelect = document.getElementById('examGenScope');
    if (scopeSelect) {
        scopeSelect.value = 'school';
        scopeSelect.disabled = true;
    }
    const schoolGroup = document.getElementById('examSchoolGroup');
    if (schoolGroup) schoolGroup.style.display = 'none';
    const deptGroup = document.getElementById('examDeptGroup');
    if (deptGroup) deptGroup.style.display = 'none';

    modal.style.display = 'block';
    document.body.style.overflow = 'hidden';
};

window.generateExamTimetable = async function() {
    const schoolId = document.querySelector('.dean-dashboard')?.dataset.schoolId;
    if (!schoolId) {
        window.showToast('School ID not found. Please ensure you are logged in as a dean.', 'danger');
        return;
    }

    const semester = parseInt(document.getElementById('examGenSemester').value);
    const academicYear = document.getElementById('examGenAcademicYear').value;
    const startDate = document.getElementById('examGenStartDate').value;
    const endDate = document.getElementById('examGenEndDate').value;
    const examType = document.getElementById('examGenType').value;
    const algorithm = document.getElementById('examGenAlgorithm').value;
    const considerExisting = document.getElementById('examGenConsiderExisting').checked;

    if (!semester || !academicYear || !startDate || !endDate || !examType) {
        window.showToast('Please fill all required fields', 'danger');
        return;
    }

    const payload = {
        scope_type: 'school',
        school_id: schoolId,
        semester: semester,
        academic_year: academicYear,
        start_date: startDate,
        end_date: endDate,
        exam_type: examType,
        algorithm: algorithm,
        consider_existing: considerExisting
    };

    const btn = document.querySelector('#examGenerationModal .btn-primary');
    if (btn) {
        btn.disabled = true;
        btn.textContent = 'Generating...';
    }

    try {
        if (typeof authManager === 'undefined') throw new Error('Authentication manager missing');
        const response = await authManager.authenticatedFetch('/api/deans/generate-exam/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const result = await response.json();
        if (!response.ok || !result.success) {
            throw new Error(result.message || 'Generation failed');
        }
        window.showToast('Exam timetable generation started!', 'success');
        window.closeModal('examGenerationModal');
    } catch (error) {
        window.showToast(error.message, 'danger');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.textContent = 'Generate';
        }
    }
};

// ==================== MODAL HELPERS ====================
if (typeof window.loadLecturersForHOD !== 'function') {
    window.loadLecturersForHOD = async function() {
        const select = document.getElementById('deptHOD');
        if (!select) return;
        select.innerHTML = '<option value="">Loading...</option>';
        try {
            if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
                throw new Error('Not authenticated');
            }
            const response = await authManager.authenticatedFetch('/api/lecturers/');
            if (!response.ok) throw new Error('Failed to load lecturers');
            const data = await response.json();
            const lecturers = data.results || data;
            select.innerHTML = '<option value="">Select HOD</option>';
            lecturers.forEach(l => {
                const name = l.full_name || (l.user?.full_name) || l.email;
                select.innerHTML += `<option value="${l.id}">${safeEscapeHtml(name)}</option>`;
            });
        } catch (error) {
            console.error(error);
            select.innerHTML = '<option value="">Error loading lecturers</option>';
            window.showToast('Failed to load lecturers', 'danger');
        }
    };
}

if (typeof window.loadVenuesForEvent !== 'function') {
    window.loadVenuesForEvent = async function() {
        const select = document.getElementById('eventVenue');
        if (!select) return;
        select.innerHTML = '<option value="">Loading...</option>';
        try {
            if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
                throw new Error('Not authenticated');
            }
            const response = await authManager.authenticatedFetch('/api/venues/');
            if (!response.ok) throw new Error('Failed to load venues');
            const data = await response.json();
            const venues = data.results || data;
            select.innerHTML = '<option value="">Select Venue</option>';
            venues.forEach(v => {
                select.innerHTML += `<option value="${v.id}">${safeEscapeHtml(v.name)} (Cap. ${v.capacity})</option>`;
            });
        } catch (error) {
            console.error(error);
            select.innerHTML = '<option value="">Error loading venues</option>';
            window.showToast('Failed to load venues', 'danger');
        }
    };
}

// ==================== DASHBOARD INITIALIZATION ====================
if (typeof window.deanManager === 'undefined') {
    class DeanManager {
        constructor() {
            this.schoolId = document.querySelector('.dean-dashboard')?.dataset.schoolId || null;
        }
        async initialize() {
            if (typeof window.refreshDashboard === 'function') {
                window.refreshDashboard();
            } else {
                window.location.reload();
            }
        }
    }
    window.deanManager = new DeanManager();
}

// ==================== EXPORT (if module system) ====================
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { safeEscapeHtml, DeanManager };
}