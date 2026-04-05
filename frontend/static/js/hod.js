// ============================================
// HOD Utilities – for standalone pages
// (Safe version – uses global closeModal/showToast from base.html)
// ============================================

console.log('hod.js loaded');

// Helper: escape HTML
function safeEscapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Helper: get department ID from the dashboard element (if present)
function getDepartmentId() {
    const dashboard = document.querySelector('.hod-dashboard');
    return dashboard ? dashboard.dataset.departmentId : null;
}

// ==================== EXAM TIMETABLE GENERATION ====================

// Show the exam generation modal (must be present in the template)
window.showExamGenerationModal = function() {
    const modal = document.getElementById('examGenerationModal');
    if (!modal) {
        console.warn('Exam generation modal not found in the template.');
        window.showToast('Exam generation modal not available', 'danger');
        return;
    }

    // Reset form fields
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

    // Load departments (for department scope) or schools (for school scope) if needed
    const scopeSelect = document.getElementById('examGenScope');
    if (scopeSelect) {
        const event = new Event('change');
        scopeSelect.dispatchEvent(event);
    }

    modal.style.display = 'block';
    document.body.style.overflow = 'hidden';
};

// Generate exam timetable (called from modal)
window.generateExamTimetable = async function() {
    const scope = document.getElementById('examGenScope').value;
    const semester = parseInt(document.getElementById('examGenSemester').value);
    const academicYear = document.getElementById('examGenAcademicYear').value;
    const startDate = document.getElementById('examGenStartDate').value;
    const endDate = document.getElementById('examGenEndDate').value;
    const examType = document.getElementById('examGenType').value; // 'cat' or 'exam'
    const algorithm = document.getElementById('examGenAlgorithm').value;
    const considerExisting = document.getElementById('examGenConsiderExisting').checked;

    const payload = {
        semester: semester,
        academic_year: academicYear,
        start_date: startDate,
        end_date: endDate,
        exam_type: examType,
        algorithm: algorithm,
        consider_existing: considerExisting
    };

    if (scope === 'university') {
        payload.scope_type = 'university';
    } else if (scope === 'school') {
        const schoolId = document.getElementById('examGenSchool').value;
        if (!schoolId) {
            window.showToast('Please select a school', 'danger');
            return;
        }
        payload.school_id = parseInt(schoolId);
        payload.scope_type = 'school';
    } else if (scope === 'department') {
        const departmentId = document.getElementById('examGenDepartment').value;
        if (!departmentId) {
            window.showToast('Please select a department', 'danger');
            return;
        }
        payload.department_id = parseInt(departmentId);
        payload.scope_type = 'department';
    } else {
        window.showToast('Invalid scope selected', 'danger');
        return;
    }

    const btn = document.querySelector('#examGenerationModal .btn-primary');
    if (btn) {
        btn.disabled = true;
        btn.textContent = 'Generating...';
    }

    try {
        if (typeof authManager === 'undefined') throw new Error('Authentication manager missing');
        const response = await authManager.authenticatedFetch('/api/exams/generate/', {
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
        if (typeof loadExamSchedule === 'function') loadExamSchedule();
    } catch (error) {
        window.showToast(error.message, 'danger');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.textContent = 'Generate';
        }
    }
};

// ==================== REPORT GENERATION ====================
window.generateReport = function() {
    window.location.href = '/reports/';
};

// ==================== LOAD FUNCTIONS (for standalone pages) ====================
async function loadLecturers(containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    container.innerHTML = '<div class="spinner"></div>';
    try {
        if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
            throw new Error('Not authenticated');
        }
        const departmentId = getDepartmentId();
        let url = '/api/hod/lecturers/';
        if (departmentId) url += `?department=${departmentId}`;
        const response = await authManager.authenticatedFetch(url);
        if (!response.ok) throw new Error('Failed to load lecturers');

        const data = await response.json();
        const lecturers = data.results || data;
        if (!lecturers.length) {
            container.innerHTML = '<div class="empty-state">No lecturers found in your department.</div>';
            return;
        }

        let html = '<div class="row g-3">';
        lecturers.forEach(l => {
            const fullName = l.full_name || (l.user?.full_name) || 'Unknown';
            const email = l.email || (l.user?.email) || 'No email';
            html += `
                <div class="col-md-6 col-lg-4">
                    <div class="card h-100 lecturer-card">
                        <div class="card-body">
                            <h5 class="card-title">${safeEscapeHtml(fullName)}</h5>
                            <p class="card-text">Email: ${safeEscapeHtml(email)}<br>Title: ${safeEscapeHtml(l.title || '')}<br>Specialization: ${safeEscapeHtml(l.specialization || '')}</p>
                        </div>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        container.innerHTML = html;
    } catch (error) {
        console.error(error);
        container.innerHTML = '<div class="alert alert-danger">Error loading lecturers. Please try again.</div>';
        window.showToast('Failed to load lecturers', 'danger');
    }
}

async function loadCourses(containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    container.innerHTML = '<div class="spinner"></div>';
    try {
        if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
            throw new Error('Not authenticated');
        }
        const departmentId = getDepartmentId();
        let url = '/api/hod/units/';
        if (departmentId) url += `?department=${departmentId}`;
        const response = await authManager.authenticatedFetch(url);
        if (!response.ok) throw new Error('Failed to load units');

        const data = await response.json();
        let units = data.results || data;
        if (!units.length) {
            container.innerHTML = '<div class="empty-state">No units found in your department.</div>';
            return;
        }

        // Group units by course
        const coursesMap = new Map();
        units.forEach(unit => {
            const courseId = unit.course_id;
            if (!coursesMap.has(courseId)) {
                coursesMap.set(courseId, {
                    code: unit.course_code,
                    name: unit.course_name,
                    units: []
                });
            }
            coursesMap.get(courseId).units.push(unit);
        });

        const courses = Array.from(coursesMap.values());
        let html = '<div class="accordion" id="coursesAccordion">';
        courses.forEach((course, idx) => {
            const unitsHtml = course.units.length ?
                '<ul class="list-group">' +
                course.units.map(u => `<li class="list-group-item">${safeEscapeHtml(u.code)} – ${safeEscapeHtml(u.name)}</li>`).join('') +
                '</ul>' :
                '<p>No units assigned.</p>';

            html += `
                <div class="accordion-item">
                    <h2 class="accordion-header" id="heading${idx}">
                        <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#collapse${idx}" aria-expanded="false" aria-controls="collapse${idx}">
                            ${safeEscapeHtml(course.code)} – ${safeEscapeHtml(course.name)}
                        </button>
                    </h2>
                    <div id="collapse${idx}" class="accordion-collapse collapse" aria-labelledby="heading${idx}" data-bs-parent="#coursesAccordion">
                        <div class="accordion-body">
                            ${unitsHtml}
                        </div>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        container.innerHTML = html;
    } catch (error) {
        console.error(error);
        container.innerHTML = '<div class="alert alert-danger">Error loading courses and units.</div>';
        window.showToast('Failed to load courses', 'danger');
    }
}

async function loadRequests(containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    container.innerHTML = '<div class="spinner"></div>';
    try {
        if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
            throw new Error('Not authenticated');
        }
        const departmentId = getDepartmentId();
        let url = '/api/hod/timetable-requests/';
        if (departmentId) url += `?department=${departmentId}`;
        const response = await authManager.authenticatedFetch(url);
        if (!response.ok) throw new Error('Failed to load requests');

        const data = await response.json();
        const requests = data.results || data;
        if (!requests.length) {
            container.innerHTML = '<div class="empty-state">No change requests.</div>';
            return;
        }

        let html = '<table class="table table-striped"><thead>';
        html += '<tr><th>Type</th><th>Reason</th><th>Status</th><th>Priority</th><th>Date</th></tr>';
        html += '</thead><tbody>';
        requests.forEach(r => {
            html += `
                <tr>
                    <td>${safeEscapeHtml(r.request_type || r.type)}</td>
                    <td>${safeEscapeHtml(r.reason)}</td>
                    <td>${safeEscapeHtml(r.status)}</td>
                    <td>${safeEscapeHtml(r.priority)}</td>
                    <td>${safeEscapeHtml(r.effective_date || r.created_at)}</td>
                </tr>
            `;
        });
        html += '</tbody></table>';
        container.innerHTML = html;
    } catch (error) {
        console.error(error);
        container.innerHTML = '<div class="alert alert-danger">Error loading requests.</div>';
        window.showToast('Failed to load requests', 'danger');
    }
}

// ==================== HELPER FUNCTIONS FOR MODALS ====================
async function loadSchoolsForExamGen() {
    const schoolSelect = document.getElementById('examGenSchool');
    if (!schoolSelect) return;
    schoolSelect.innerHTML = '<option value="">Loading...</option>';
    try {
        const response = await authManager.authenticatedFetch('/api/schools/');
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
        window.showToast('Failed to load schools', 'danger');
    }
}

async function loadDepartmentsForExamGen() {
    const deptSelect = document.getElementById('examGenDepartment');
    if (!deptSelect) return;
    deptSelect.innerHTML = '<option value="">Loading...</option>';
    try {
        const response = await authManager.authenticatedFetch('/api/departments/');
        if (!response.ok) throw new Error('Failed to load departments');
        const data = await response.json();
        const departments = data.results || data;
        deptSelect.innerHTML = '<option value="">Select Department</option>';
        departments.forEach(d => {
            deptSelect.innerHTML += `<option value="${d.id}">${safeEscapeHtml(d.name)} (${safeEscapeHtml(d.school?.name || '')})</option>`;
        });
    } catch (error) {
        console.error(error);
        deptSelect.innerHTML = '<option value="">Error loading departments</option>';
        window.showToast('Failed to load departments', 'danger');
    }
}

// ==================== MODAL EVENT LISTENERS ====================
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