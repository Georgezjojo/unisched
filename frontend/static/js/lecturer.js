// ============================================
// Lecturer Dashboard & Utilities
// Safe version – no global recursion, no duplicate definitions
// ============================================

console.log('lecturer.js loaded');

// --- Safe helpers (avoid polluting global unnecessarily) ---
function safeEscapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function safeShowToast(message, type = 'info') {
    if (typeof window.showToast === 'function') {
        window.showToast(message, type);
    } else {
        alert(`[${type.toUpperCase()}] ${message}`);
    }
}

// --- Authentication check ---
function isAuthenticated() {
    if (typeof authManager !== 'undefined' && authManager.isAuthenticated) {
        return authManager.isAuthenticated();
    }
    return !!localStorage.getItem('access_token');
}

// --- Helper for authenticated fetch ---
async function authFetch(url, options = {}) {
    let token = null;
    if (typeof authManager !== 'undefined' && authManager.token) {
        token = authManager.token;
    } else {
        token = localStorage.getItem('access_token');
    }
    if (!token) throw new Error('No authentication token');
    const headers = {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
        ...options.headers
    };
    return fetch(url, { ...options, headers });
}

// ==================== CLASS DETAILS (handles 404 gracefully) ====================
// Only define if not already defined (e.g., by dashboard inline script)
if (typeof window.showClassDetails !== 'function') {
    window.showClassDetails = async function(slotId) {
        try {
            const response = await authFetch(`/api/timetable-slots/${slotId}/`);
            if (!response.ok) {
                if (response.status === 404) {
                    safeShowToast('Class details not found. It may have been removed or is not available.', 'warning');
                } else {
                    safeShowToast('Failed to load class details.', 'danger');
                }
                return;
            }
            const slot = await response.json();

            const modalEl = document.getElementById('classDetailsModal');
            if (modalEl) {
                const titleEl = modalEl.querySelector('.modal-title');
                const bodyEl = modalEl.querySelector('.modal-body');
                if (titleEl) titleEl.textContent = `${slot.unit_code} – ${slot.unit_name}`;
                if (bodyEl) {
                    bodyEl.innerHTML = `
                        <p><strong>Lecturer:</strong> ${safeEscapeHtml(slot.lecturer_name)}</p>
                        <p><strong>Time:</strong> ${slot.day} ${slot.time_slot}</p>
                        <p><strong>Venue:</strong> ${safeEscapeHtml(slot.venue_name)}</p>
                        <p><strong>Topic:</strong> ${safeEscapeHtml(slot.topic || 'To be announced')}</p>
                    `;
                }
                modalEl.style.display = 'block';
                document.body.style.overflow = 'hidden';
            } else {
                const msg = `${slot.unit_code}: ${slot.unit_name}\nLecturer: ${slot.lecturer_name}\nTime: ${slot.day} ${slot.time_slot}\nVenue: ${slot.venue_name}`;
                safeShowToast(msg, 'info');
            }
        } catch (error) {
            console.error('Error fetching class details:', error);
            safeShowToast('Could not load class details due to network error.', 'danger');
        }
    };
}

// ==================== EXAM TIMETABLE GENERATION ====================
window.showExamGenerationModal = function() {
    const modal = document.getElementById('examGenerationModal');
    if (!modal) {
        safeShowToast('Exam generation modal not available', 'danger');
        return;
    }

    const form = document.getElementById('examGenForm');
    if (form) form.reset();

    const today = new Date();
    const nextMonday = new Date(today);
    nextMonday.setDate(today.getDate() + ((1 + 7 - today.getDay()) % 7));
    const endDate = new Date(nextMonday);
    endDate.setDate(nextMonday.getDate() + 14);

    const startInput = document.getElementById('examGenStartDate');
    const endInput = document.getElementById('examGenEndDate');
    if (startInput) startInput.value = nextMonday.toISOString().split('T')[0];
    if (endInput) endInput.value = endDate.toISOString().split('T')[0];

    const scopeSelect = document.getElementById('examGenScope');
    if (scopeSelect) {
        scopeSelect.dispatchEvent(new Event('change'));
    }

    modal.style.display = 'block';
    document.body.style.overflow = 'hidden';
};

window.generateExamTimetable = async function() {
    const scope = document.getElementById('examGenScope').value;
    const semester = parseInt(document.getElementById('examGenSemester').value);
    const academicYear = document.getElementById('examGenAcademicYear').value;
    const startDate = document.getElementById('examGenStartDate').value;
    const endDate = document.getElementById('examGenEndDate').value;
    const examType = document.getElementById('examGenType').value;
    const algorithm = document.getElementById('examGenAlgorithm').value;
    const considerExisting = document.getElementById('examGenConsiderExisting').checked;

    const payload = {
        semester,
        academic_year: academicYear,
        start_date: startDate,
        end_date: endDate,
        exam_type: examType,
        algorithm,
        consider_existing: considerExisting
    };

    if (scope === 'university') {
        payload.scope_type = 'university';
    } else if (scope === 'school') {
        const schoolId = document.getElementById('examGenSchool').value;
        if (!schoolId) {
            safeShowToast('Please select a school', 'danger');
            return;
        }
        payload.school_id = parseInt(schoolId);
        payload.scope_type = 'school';
    } else if (scope === 'department') {
        const deptId = document.getElementById('examGenDepartment').value;
        if (!deptId) {
            safeShowToast('Please select a department', 'danger');
            return;
        }
        payload.department_id = parseInt(deptId);
        payload.scope_type = 'department';
    } else {
        safeShowToast('Invalid scope selected', 'danger');
        return;
    }

    const btn = document.querySelector('#examGenerationModal .btn-primary');
    if (btn) {
        btn.disabled = true;
        btn.textContent = 'Generating...';
    }

    try {
        const response = await authFetch('/api/exams/generate/', {
            method: 'POST',
            body: JSON.stringify(payload)
        });
        const result = await response.json();
        if (!response.ok || !result.success) {
            throw new Error(result.message || 'Generation failed');
        }
        safeShowToast('Exam timetable generation started!', 'success');
        window.closeModal('examGenerationModal');
        if (typeof loadExamSchedule === 'function') loadExamSchedule();
    } catch (error) {
        safeShowToast(error.message, 'danger');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.textContent = 'Generate';
        }
    }
};

// --- Safe closeModal (does not conflict with other modals) ---
if (typeof window.closeModal === 'undefined') {
    window.closeModal = function(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.style.display = 'none';
            document.body.style.overflow = '';
        }
    };
}

// --- Load schools for exam generation ---
async function loadSchoolsForExamGen() {
    const schoolSelect = document.getElementById('examGenSchool');
    if (!schoolSelect) return;
    schoolSelect.innerHTML = '<option value="">Loading...</option>';
    try {
        const response = await authFetch('/api/schools/');
        if (!response.ok) throw new Error('Failed to load schools');
        const data = await response.json();
        const schools = data.results || data;
        schoolSelect.innerHTML = '<option value="">Select School</option>';
        schools.forEach(s => {
            schoolSelect.innerHTML += `<option value="${s.id}">${safeEscapeHtml(s.name)}</option>`;
        });
    } catch (error) {
        console.error(error);
        schoolSelect.innerHTML = '<option value="">Error loading schools</option>';
        safeShowToast('Failed to load schools', 'danger');
    }
}

async function loadDepartmentsForExamGen() {
    const deptSelect = document.getElementById('examGenDepartment');
    if (!deptSelect) return;
    deptSelect.innerHTML = '<option value="">Loading...</option>';
    try {
        const response = await authFetch('/api/departments/');
        if (!response.ok) throw new Error('Failed to load departments');
        const data = await response.json();
        const departments = data.results || data;
        deptSelect.innerHTML = '<option value="">Select Department</option>';
        departments.forEach(d => {
            const schoolName = d.school?.name || '';
            deptSelect.innerHTML += `<option value="${d.id}">${safeEscapeHtml(d.name)} (${safeEscapeHtml(schoolName)})</option>`;
        });
    } catch (error) {
        console.error(error);
        deptSelect.innerHTML = '<option value="">Error loading departments</option>';
        safeShowToast('Failed to load departments', 'danger');
    }
}

// --- Setup scope change listener for exam modal ---
document.addEventListener('DOMContentLoaded', function() {
    const scopeSelect = document.getElementById('examGenScope');
    if (scopeSelect) {
        scopeSelect.addEventListener('change', function() {
            const schoolGroup = document.getElementById('examSchoolGroup');
            const deptGroup = document.getElementById('examDeptGroup');
            if (this.value === 'university') {
                if (schoolGroup) schoolGroup.style.display = 'none';
                if (deptGroup) deptGroup.style.display = 'none';
            } else if (this.value === 'department') {
                if (schoolGroup) schoolGroup.style.display = 'none';
                if (deptGroup) deptGroup.style.display = 'block';
                loadDepartmentsForExamGen();
            } else if (this.value === 'school') {
                if (schoolGroup) schoolGroup.style.display = 'block';
                if (deptGroup) deptGroup.style.display = 'none';
                loadSchoolsForExamGen();
            }
        });
    }
});

// ==================== TEACHING UNITS & MATERIALS ====================
window.loadTeachingUnits = async function(containerId, selectId = null) {
    const container = document.getElementById(containerId);
    if (!container) return [];

    container.innerHTML = '<div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div>';
    if (!isAuthenticated()) {
        container.innerHTML = '<div class="alert alert-warning">Please log in to view your units.</div>';
        return [];
    }

    try {
        const response = await authFetch('/api/lecturer/units/');
        if (!response.ok) throw new Error('Failed to load units');
        const units = await response.json();

        if (!units.length) {
            if (containerId === 'unitsList') {
                container.innerHTML = '<div class="empty-state">No teaching units assigned.</div>';
            }
            return [];
        }

        if (containerId === 'unitsList') {
            let html = '<div class="row g-3">';
            units.forEach(u => {
                html += `
                    <div class="col-md-6 col-lg-4">
                        <div class="card h-100 unit-card">
                            <div class="card-body">
                                <h5 class="card-title">${safeEscapeHtml(u.code)} – ${safeEscapeHtml(u.name)}</h5>
                                <p class="card-text">
                                    Students: ${u.students_count || 0}<br>
                                    Schedule: ${safeEscapeHtml(u.schedule_summary || 'TBA')}<br>
                                    Venue: ${safeEscapeHtml(u.venue || 'TBA')}
                                </p>
                                <button class="btn btn-sm btn-outline-primary" onclick="viewUnitMaterials(${u.id})">Materials</button>
                                <button class="btn btn-sm btn-outline-success" onclick="viewUnitAttendance(${u.id})">Attendance</button>
                            </div>
                        </div>
                    </div>
                `;
            });
            html += '</div>';
            container.innerHTML = html;
        }

        if (selectId) {
            const select = document.getElementById(selectId);
            if (select) {
                select.innerHTML = '<option value="">Select Unit</option>';
                units.forEach(u => {
                    select.innerHTML += `<option value="${u.id}">${safeEscapeHtml(u.code)} – ${safeEscapeHtml(u.name)}</option>`;
                });
            }
        }

        return units;
    } catch (error) {
        console.error('Error loading teaching units:', error);
        if (containerId === 'unitsList') {
            container.innerHTML = '<div class="alert alert-danger">Error loading units. Please try again.</div>';
        }
        safeShowToast('Failed to load teaching units', 'danger');
        return [];
    }
};

window.loadUnitMaterials = async function(unitId, containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    container.innerHTML = '<div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div>';
    if (!isAuthenticated()) {
        container.innerHTML = '<div class="alert alert-warning">Please log in.</div>';
        return;
    }

    try {
        const response = await authFetch(`/api/materials/?unit=${unitId}`);
        if (!response.ok) throw new Error('Failed to load materials');
        const materials = await response.json();

        if (!materials.length) {
            container.innerHTML = '<div class="empty-state">No materials for this unit.</div>';
            return;
        }

        let html = '<ul class="list-group">';
        materials.forEach(m => {
            html += `
                <li class="list-group-item d-flex justify-content-between align-items-center">
                    <div>
                        <strong>${safeEscapeHtml(m.title)}</strong> (${safeEscapeHtml(m.type)})<br>
                        <small>${safeEscapeHtml(m.description || '')}</small>
                    </div>
                    <a href="${m.file_url}" class="btn btn-sm btn-primary" target="_blank">Download</a>
                </li>
            `;
        });
        html += '</ul>';
        container.innerHTML = html;
    } catch (error) {
        console.error('Error loading materials:', error);
        container.innerHTML = '<div class="alert alert-danger">Error loading materials.</div>';
        safeShowToast('Failed to load materials', 'danger');
    }
};

window.loadAttendanceRecords = async function(containerId, unitId = '') {
    const container = document.getElementById(containerId);
    if (!container) return;

    container.innerHTML = '<div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div>';
    if (!isAuthenticated()) {
        container.innerHTML = '<div class="alert alert-warning">Please log in.</div>';
        return;
    }

    try {
        let url = '/api/lecturer/attendance/';
        if (unitId) url += `?unit=${unitId}`;
        const response = await authFetch(url);
        if (!response.ok) throw new Error('Failed to load attendance');
        const records = await response.json();

        if (!records.length) {
            container.innerHTML = '<div class="empty-state">No attendance records found.</div>';
            return;
        }

        let html = '<table class="table table-striped"><thead><tr><th>Date</th><th>Unit</th><th>Present</th><th>Total</th><th>%</th></table></thead><tbody>';
        records.forEach(r => {
            const percent = r.total ? Math.round((r.present / r.total) * 100) : 0;
            html += `<tr><td>${r.date}</td><td>${safeEscapeHtml(r.unit_code)}</td><td>${r.present}</td><td>${r.total}</td><td>${percent}%</td></tr>`;
        });
        html += '</tbody></table>';
        container.innerHTML = html;
    } catch (error) {
        console.error('Error loading attendance:', error);
        container.innerHTML = '<div class="alert alert-danger">Error loading attendance.</div>';
        safeShowToast('Failed to load attendance', 'danger');
    }
};

// --- Placeholder navigation functions (can be overridden) ---
window.viewUnitMaterials = window.viewUnitMaterials || function(unitId) {
    window.location.href = `/materials/?unit=${unitId}`;
};
window.viewUnitAttendance = window.viewUnitAttendance || function(unitId) {
    window.location.href = `/attendance/?unit=${unitId}`;
};