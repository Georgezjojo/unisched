// ============================================
// University Timetabler Dashboard – Frontend Logic
// ============================================

console.log('university_timetabler.js loaded');

// Helper: escape HTML
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Safe toast (uses global window.showToast if available)
function safeToast(message, type = 'info') {
    if (typeof window.showToast === 'function') {
        window.showToast(message, type);
    } else {
        alert(`[${type.toUpperCase()}] ${message}`);
    }
}

// ==================== OVERVIEW STATS ====================
async function loadStats() {
    try {
        const schoolsResp = await authManager.authenticatedFetch('/api/schools/?page=1&page_size=1');
        if (schoolsResp.ok) {
            const data = await schoolsResp.json();
            document.getElementById('schools').textContent = data.count || 0;
        }
        const deptsResp = await authManager.authenticatedFetch('/api/departments/?page=1&page_size=1');
        if (deptsResp.ok) {
            const data = await deptsResp.json();
            document.getElementById('departments').textContent = data.count || 0;
        }
        const lectResp = await authManager.authenticatedFetch('/api/lecturers/');
        if (lectResp.ok) {
            const data = await lectResp.json();
            document.getElementById('lecturers').textContent = data.count !== undefined ? data.count : (Array.isArray(data) ? data.length : 0);
        }
        const studResp = await authManager.authenticatedFetch('/api/students/');
        if (studResp.ok) {
            const data = await studResp.json();
            document.getElementById('students').textContent = data.count !== undefined ? data.count : (Array.isArray(data) ? data.length : 0);
        }
    } catch (e) {
        console.error('Error loading stats:', e);
    }
}

// ==================== OVERVIEW PREVIEWS ====================
async function loadSchoolsPreview() {
    const container = document.getElementById('schoolsPreview');
    if (!container) return;
    container.innerHTML = '<div class="spinner"></div>';
    try {
        const response = await authManager.authenticatedFetch('/api/schools/?page=1&page_size=5');
        if (!response.ok) throw new Error('Failed to load schools');
        const data = await response.json();
        const schools = data.results || data;
        if (!schools.length) {
            container.innerHTML = '<div class="empty-state">No schools found</div>';
            return;
        }
        let html = '<ul class="list-group list-group-flush">';
        schools.forEach(school => {
            html += `<li class="list-group-item d-flex justify-content-between align-items-center">
                        ${escapeHtml(school.name)}
                        <span class="badge bg-primary">${escapeHtml(school.code)}</span>
                    </li>`;
        });
        html += '</ul>';
        container.innerHTML = html;
    } catch (error) {
        container.innerHTML = `<div class="alert alert-danger">${error.message}</div>`;
    }
}

async function loadTimetableRequestsPreview() {
    const container = document.getElementById('timetableRequestsPreview');
    if (!container) return;
    container.innerHTML = '<div class="spinner"></div>';
    // Mock: no real endpoint yet
    setTimeout(() => {
        container.innerHTML = '<div class="empty-state">No pending requests</div>';
        document.getElementById('timetableRequestsCount').textContent = '0';
    }, 500);
}

async function loadVenueConflictsPreview() {
    const container = document.getElementById('venueConflicts');
    if (!container) return;
    container.innerHTML = '<div class="spinner"></div>';
    try {
        const timetablesResp = await authManager.authenticatedFetch('/api/timetables/?status=published&page=1&page_size=1');
        if (!timetablesResp.ok) throw new Error('No timetables found');
        const timetablesData = await timetablesResp.json();
        const timetables = timetablesData.results || timetablesData;
        if (!timetables.length) {
            container.innerHTML = '<div class="empty-state">No timetables to check conflicts</div>';
            return;
        }
        const latestTimetable = timetables[0];
        const conflictResp = await authManager.authenticatedFetch('/api/timetables/check-conflicts/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ timetable_id: latestTimetable.id })
        });
        if (!conflictResp.ok) throw new Error('Failed to check conflicts');
        const conflicts = await conflictResp.json();
        const conflictList = conflicts.conflicts || [];
        if (!conflictList.length) {
            container.innerHTML = '<div class="empty-state">No conflicts detected</div>';
            return;
        }
        let html = '';
        conflictList.slice(0, 3).forEach(c => {
            html += `<div class="conflict-item">${escapeHtml(c.message)}</div>`;
        });
        if (conflictList.length > 3) {
            html += `<div class="text-center mt-2"><button class="btn btn-sm btn-link" onclick="switchSection('conflicts')">View all ${conflictList.length} conflicts</button></div>`;
        }
        container.innerHTML = html;
    } catch (error) {
        console.error(error);
        container.innerHTML = '<div class="empty-state">Unable to check conflicts</div>';
    }
}

async function loadSystemActivities() {
    const container = document.getElementById('systemActivities');
    if (!container) return;
    container.innerHTML = '<div class="spinner"></div>';
    try {
        const response = await authManager.authenticatedFetch('/api/system-logs/?page=1&page_size=5');
        if (!response.ok) throw new Error('Failed to load activities');
        const data = await response.json();
        const logs = data.results || data;
        if (!logs.length) {
            container.innerHTML = '<div class="empty-state">No recent activities</div>';
            return;
        }
        let html = '';
        logs.forEach(log => {
            const date = new Date(log.created_at).toLocaleString();
            html += `<div class="activity-item">
                        <div class="activity-time">${date}</div>
                        <div class="activity-content">${escapeHtml(log.action)}</div>
                    </div>`;
        });
        container.innerHTML = html;
    } catch (error) {
        container.innerHTML = '<div class="empty-state">No recent activities</div>';
    }
}

async function loadUpcomingEvents() {
    const container = document.getElementById('upcomingEvents');
    if (!container) return;
    container.innerHTML = '<div class="spinner"></div>';
    try {
        const response = await authManager.authenticatedFetch('/api/events/?upcoming=true&page=1&page_size=5');
        if (!response.ok) throw new Error('Failed to load events');
        const data = await response.json();
        const events = data.results || data;
        if (!events.length) {
            container.innerHTML = '<div class="empty-state">No upcoming events</div>';
            return;
        }
        let html = '';
        events.forEach(event => {
            const date = new Date(event.start_datetime).toLocaleDateString();
            html += `<div class="event-item p-2 border-bottom">
                        <div><strong>${escapeHtml(event.title)}</strong></div>
                        <small class="text-muted">${date}</small>
                        <div class="small">${escapeHtml(event.venue?.name || 'No venue')}</div>
                    </div>`;
        });
        container.innerHTML = html;
    } catch (error) {
        console.error(error);
        container.innerHTML = '<div class="empty-state">No upcoming events</div>';
    }
}

async function loadLastGenerationTime() {
    const container = document.getElementById('lastGeneration');
    if (!container) return;
    try {
        const response = await authManager.authenticatedFetch('/api/timetables/?page=1&page_size=1&ordering=-generated_at');
        if (!response.ok) throw new Error('Failed');
        const data = await response.json();
        const timetables = data.results || data;
        if (timetables.length) {
            const last = new Date(timetables[0].generated_at);
            container.textContent = last.toLocaleString();
        } else {
            container.textContent = 'Never';
        }
    } catch (error) {
        container.textContent = 'Unknown';
    }
}

// ==================== FULL SECTION LOADERS ====================
async function loadSchoolsFull() {
    const container = document.getElementById('schoolsTable');
    if (!container) return;
    container.innerHTML = '<div class="spinner"></div>';
    try {
        const response = await authManager.authenticatedFetch('/api/schools/');
        if (!response.ok) throw new Error('Failed to load schools');
        const data = await response.json();
        const schools = data.results || data;
        if (!schools.length) {
            container.innerHTML = '<div class="empty-state">No schools found</div>';
            return;
        }
        let html = '<table class="table"><thead><th>School</th><th>Code</th><th>Dean</th><th>Actions</th></thead><tbody>';
        schools.forEach(school => {
            html += `
                <tr>
                    <td>${escapeHtml(school.name)}</td>
                    <td>${escapeHtml(school.code)}</td>
                    <td>${escapeHtml(school.dean?.full_name || 'Not assigned')}</td>
                    <td><button class="btn btn-sm btn-info" onclick="viewSchoolTimetables('${school.id}')">Timetables</button></td>
                </tr>`;
        });
        html += '</tbody></table>';
        container.innerHTML = html;
    } catch (error) {
        container.innerHTML = `<div class="alert alert-danger">${error.message}</div>`;
    }
}

async function loadDepartmentsFull() {
    const container = document.getElementById('departmentsTable');
    if (!container) return;
    container.innerHTML = '<div class="spinner"></div>';
    try {
        const response = await authManager.authenticatedFetch('/api/university-timetabler/departments/');
        if (!response.ok) throw new Error('Failed to load departments');
        const departments = await response.json(); // expects array with school name included
        if (!departments.length) {
            container.innerHTML = '<div class="empty-state">No departments found</div>';
            return;
        }
        let html = '<table class="table"><thead><th>Department</th><th>Code</th><th>School</th><th>HOD</th><th>Actions</th></thead><tbody>';
        departments.forEach(dept => {
            const schoolName = dept.school?.name || 'N/A';
            const hodName = dept.hod?.full_name || 'Not assigned';
            html += `
                <tr>
                    <td>${escapeHtml(dept.name)}</td>
                    <td>${escapeHtml(dept.code)}</td>
                    <td>${escapeHtml(schoolName)}</td>
                    <td>${escapeHtml(hodName)}</td>
                    <td><button class="btn btn-sm btn-info" onclick="viewDepartmentTimetables(${dept.id})">Timetables</button></td>
                </tr>`;
        });
        html += '</tbody></table>';
        container.innerHTML = html;
    } catch (error) {
        container.innerHTML = `<div class="alert alert-danger">${error.message}</div>`;
    }
}

async function loadTimetablesFull() {
    const container = document.getElementById('universityTimetables');
    if (!container) return;
    container.innerHTML = '<div class="spinner"></div>';
    try {
        const response = await authManager.authenticatedFetch('/api/timetables/');
        if (!response.ok) throw new Error('Failed to load timetables');
        const data = await response.json();
        const timetables = data.results || data;
        if (!timetables.length) {
            container.innerHTML = '<div class="empty-state">No timetables generated yet</div>';
            return;
        }
        let html = '<div class="row">';
        timetables.forEach(tt => {
            const statusClass = tt.status === 'published' ? 'badge-success' : 'badge-warning';
            html += `
                <div class="col-md-6 col-lg-4 mb-3">
                    <div class="timetable-card">
                        <h5>${escapeHtml(tt.name)}</h5>
                        <p>Semester ${tt.semester} - ${tt.academic_year}</p>
                        <p>School: ${escapeHtml(tt.school?.name || 'N/A')}</p>
                        <p>Status: <span class="badge ${statusClass}">${tt.status}</span></p>
                        <div class="mt-2">
                            <button class="btn btn-sm btn-primary" onclick="viewTimetableDetails('${tt.id}')">View</button>
                            <button class="btn btn-sm btn-success" onclick="publishTimetable('${tt.id}')" ${tt.status === 'published' ? 'disabled' : ''}>Publish</button>
                        </div>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        container.innerHTML = html;
    } catch (error) {
        container.innerHTML = `<div class="alert alert-danger">${error.message}</div>`;
    }
}

async function loadRequestsFull() {
    const container = document.getElementById('requestsContainer');
    if (!container) return;
    container.innerHTML = '<div class="spinner"></div>';
    setTimeout(() => {
        container.innerHTML = '<div class="empty-state">No pending requests</div>';
    }, 500);
}

async function loadConflictsFull() {
    const container = document.getElementById('conflictsContainer');
    if (!container) return;
    container.innerHTML = '<div class="spinner"></div>';
    try {
        const response = await authManager.authenticatedFetch('/api/university-timetabler/conflicts/');
        if (!response.ok) throw new Error('Failed to load conflicts');
        const conflicts = await response.json();
        if (!conflicts.length) {
            container.innerHTML = '<div class="empty-state">No conflicts found</div>';
            return;
        }
        let html = '';
        conflicts.forEach(c => {
            html += `
                <div class="conflict-item">
                    <strong>Venue: ${escapeHtml(c.venue)}</strong><br>
                    Day: ${escapeHtml(c.day)}, Time: ${escapeHtml(c.time)}, Week: ${c.week}<br>
                    Units: ${escapeHtml(c.units.join(', '))}<br>
                    <button class="btn btn-sm btn-warning mt-2" onclick="resolveConflict(${c.id})">Resolve</button>
                </div>
            `;
        });
        container.innerHTML = html;
    } catch (error) {
        container.innerHTML = `<div class="alert alert-danger">${error.message}</div>`;
    }
}

// ==================== TIMETABLE GENERATION MODAL ====================
window.showGenerateTimetableModal = function() {
    const modal = document.getElementById('generateTimetableModal');
    if (!modal) return;
    modal.style.display = 'block';
    document.body.style.overflow = 'hidden';

    document.getElementById('previewContainer').style.display = 'none';

    // Load schools into dropdown if empty
    const schoolSelect = document.getElementById('genSchool');
    if (schoolSelect.options.length <= 1) {
        authManager.authenticatedFetch('/api/schools/')
            .then(res => res.json())
            .then(data => {
                const schools = data.results || data;
                schoolSelect.innerHTML = '<option value="">Select School</option>';
                schools.forEach(s => {
                    schoolSelect.innerHTML += `<option value="${s.id}">${escapeHtml(s.name)}</option>`;
                });
            })
            .catch(err => console.error(err));
    }

    // Set default dates (next Monday as start, +90 days as end)
    const start = new Date();
    start.setDate(start.getDate() + ((1 + 7 - start.getDay()) % 7));
    document.getElementById('genStartDate').value = start.toISOString().split('T')[0];
    const end = new Date(start);
    end.setDate(start.getDate() + 90);
    document.getElementById('genEndDate').value = end.toISOString().split('T')[0];

    // Populate academic year
    const yearSelect = document.getElementById('genAcademicYear');
    if (yearSelect.options.length <= 1) {
        const currentYear = new Date().getFullYear();
        for (let y = 2025; y <= currentYear + 3; y++) {
            const option = document.createElement('option');
            option.value = y;
            option.textContent = `${y}/${y+1}`;
            yearSelect.appendChild(option);
        }
        yearSelect.value = currentYear >= 2025 ? currentYear : 2025;
    }

    // Scope change handler
    const scopeSelect = document.getElementById('genScope');
    const schoolGroup = document.getElementById('schoolGroup');
    const deptGroup = document.getElementById('deptGroup');
    const deptSelect = document.getElementById('genDepartment');

    function updateScopeVisibility() {
        const value = scopeSelect.value;
        if (value === 'university') {
            schoolGroup.style.display = 'none';
            deptGroup.style.display = 'none';
        } else if (value === 'school') {
            schoolGroup.style.display = 'block';
            deptGroup.style.display = 'none';
        } else if (value === 'department') {
            schoolGroup.style.display = 'none';
            deptGroup.style.display = 'block';
            if (deptSelect.options.length <= 1) {
                authManager.authenticatedFetch('/api/departments/')
                    .then(res => res.json())
                    .then(data => {
                        const depts = data.results || data;
                        deptSelect.innerHTML = '<option value="">Select Department</option>';
                        depts.forEach(d => {
                            deptSelect.innerHTML += `<option value="${d.id}">${escapeHtml(d.name)} (${escapeHtml(d.school?.name || '')})</option>`;
                        });
                    })
                    .catch(err => console.error(err));
            }
        }
    }
    scopeSelect.onchange = updateScopeVisibility;
    updateScopeVisibility();
};

window.showPreview = async function() {
    const previewContainer = document.getElementById('previewContainer');
    previewContainer.style.display = 'block';
    previewContainer.innerHTML = '<div class="text-center"><div class="spinner"></div> Loading preview...</div>';

    const scope = document.getElementById('genScope').value;
    let payload = {
        semester: parseInt(document.getElementById('genSemester').value),
        academic_year: parseInt(document.getElementById('genAcademicYear').value),
        start_date: document.getElementById('genStartDate').value,
        end_date: document.getElementById('genEndDate').value,
        algorithm: document.getElementById('genAlgorithm').value,
        consider_existing: document.getElementById('considerExisting').checked
    };

    if (scope === 'university') {
        payload.scope_type = 'university';
    } else if (scope === 'school') {
        const schoolId = document.getElementById('genSchool').value;
        if (!schoolId) {
            safeToast('Please select a school', 'danger');
            previewContainer.innerHTML = '<div class="alert alert-danger">Please select a school first.</div>';
            return;
        }
        payload.school_id = parseInt(schoolId);
    } else if (scope === 'department') {
        const deptId = document.getElementById('genDepartment').value;
        if (!deptId) {
            safeToast('Please select a department', 'danger');
            previewContainer.innerHTML = '<div class="alert alert-danger">Please select a department first.</div>';
            return;
        }
        payload.department_id = parseInt(deptId);
    }

    try {
        const response = await authManager.authenticatedFetch('/api/timetables/generate/preview/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.message || 'Preview failed');
        }

        let statsHtml = `
            <div class="preview-stat"><span>Total Units:</span> ${data.total_units}</div>
            <div class="preview-stat"><span>Total Lecturers:</span> ${data.total_lecturers}</div>
            <div class="preview-stat"><span>Total Venues:</span> ${data.total_venues}</div>
        `;
        if (data.units_without_lecturer > 0) {
            statsHtml += `<div class="preview-stat warning"><span>Units without lecturer:</span> ${data.units_without_lecturer}</div>`;
        }

        let unitsHtml = '';
        (data.sample_units || []).forEach(u => {
            unitsHtml += `<div class="small mb-1">${escapeHtml(u.code)} - ${escapeHtml(u.name)}${!u.has_lecturer ? ' <span class="text-danger">(No lecturer)</span>' : ''}</div>`;
        });
        if (!unitsHtml) unitsHtml = '<div class="small">No units found</div>';

        let lecturersHtml = '';
        (data.sample_lecturers || []).forEach(l => {
            lecturersHtml += `<div class="small mb-1">${escapeHtml(l.name)} (${l.teachable_units} units)</div>`;
        });
        if (!lecturersHtml) lecturersHtml = '<div class="small">No lecturers found</div>';

        const messageHtml = `<div class="small">${escapeHtml(data.message)}</div>`;

        previewContainer.innerHTML = `
            <h5>Preview Data</h5>
            <div class="mb-2">${statsHtml}</div>
            <div class="row">
                <div class="col-md-6">
                    <strong>Sample Units (first 5)</strong>
                    <div class="sample-list">${unitsHtml}</div>
                </div>
                <div class="col-md-6">
                    <strong>Sample Lecturers (first 5)</strong>
                    <div class="sample-list">${lecturersHtml}</div>
                </div>
            </div>
            <div class="text-muted small mt-2">${messageHtml}</div>
        `;
    } catch (error) {
        previewContainer.innerHTML = `<div class="alert alert-danger">${error.message}</div>`;
        safeToast(error.message, 'danger');
    }
};

window.submitGenerateTimetable = async function() {
    const scope = document.getElementById('genScope').value;
    let payload = {
        semester: parseInt(document.getElementById('genSemester').value),
        academic_year: parseInt(document.getElementById('genAcademicYear').value),
        start_date: document.getElementById('genStartDate').value,
        end_date: document.getElementById('genEndDate').value,
        algorithm: document.getElementById('genAlgorithm').value,
        consider_existing: document.getElementById('considerExisting').checked
    };

    if (scope === 'university') {
        payload.scope_type = 'university';
    } else if (scope === 'school') {
        const schoolId = document.getElementById('genSchool').value;
        if (!schoolId) {
            safeToast('Please select a school', 'danger');
            return;
        }
        payload.school_id = parseInt(schoolId);
    } else if (scope === 'department') {
        const deptId = document.getElementById('genDepartment').value;
        if (!deptId) {
            safeToast('Please select a department', 'danger');
            return;
        }
        payload.department_id = parseInt(deptId);
    }

    const btn = document.querySelector('#generateTimetableModal .btn-primary');
    btn.disabled = true;
    btn.textContent = 'Generating...';
    try {
        const response = await authManager.authenticatedFetch('/api/timetables/generate/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const result = await response.json();
        if (!response.ok || !result.success) {
            throw new Error(result.message || 'Generation failed');
        }
        safeToast('Timetable generation started!', 'success');
        window.closeModal('generateTimetableModal');
        refreshDashboard();
    } catch (error) {
        safeToast(error.message, 'danger');
    } finally {
        btn.disabled = false;
        btn.textContent = 'Generate';
    }
};

// ==================== PUBLISH TIMETABLE ====================
window.publishTimetable = async function(timetableId) {
    if (!confirm('Publishing will notify all students and lecturers. Continue?')) return;
    try {
        const response = await authManager.authenticatedFetch(`/api/timetables/${timetableId}/publish/`, {
            method: 'POST'
        });
        if (!response.ok) throw new Error('Failed to publish');
        safeToast('Timetable published successfully', 'success');
        refreshDashboard();
    } catch (error) {
        safeToast(error.message, 'danger');
    }
};

// ==================== EXAM GENERATION ====================
window.showExamGenerationModal = function() {
    const modal = document.getElementById('examGenerationModal');
    if (!modal) return;
    modal.style.display = 'block';
    document.body.style.overflow = 'hidden';

    document.getElementById('examPreviewContainer').style.display = 'none';

    const yearSelect = document.getElementById('examGenAcademicYear');
    const currentYear = new Date().getFullYear();
    yearSelect.innerHTML = '';
    for (let y = 2025; y <= currentYear + 3; y++) {
        const option = document.createElement('option');
        option.value = y;
        option.textContent = `${y}/${y+1}`;
        yearSelect.appendChild(option);
    }
    yearSelect.value = currentYear >= 2025 ? currentYear : 2025;

    const today = new Date();
    const nextMonday = new Date(today);
    nextMonday.setDate(today.getDate() + ((1 + 7 - today.getDay()) % 7));
    const endDate = new Date(nextMonday);
    endDate.setDate(nextMonday.getDate() + 14);
    document.getElementById('examGenStartDate').value = nextMonday.toISOString().split('T')[0];
    document.getElementById('examGenEndDate').value = endDate.toISOString().split('T')[0];

    const scopeSelect = document.getElementById('examGenScope');
    if (scopeSelect) {
        const event = new Event('change');
        scopeSelect.dispatchEvent(event);
    }
};

window.showExamPreview = async function() {
    const previewContainer = document.getElementById('examPreviewContainer');
    previewContainer.style.display = 'block';
    previewContainer.innerHTML = '<div class="text-center"><div class="spinner"></div> Loading preview...</div>';

    const scope = document.getElementById('examGenScope').value;
    const payload = {
        semester: parseInt(document.getElementById('examGenSemester').value),
        academic_year: parseInt(document.getElementById('examGenAcademicYear').value),
        start_date: document.getElementById('examGenStartDate').value,
        end_date: document.getElementById('examGenEndDate').value,
        exam_type: document.getElementById('examGenType').value,
        algorithm: document.getElementById('examGenAlgorithm').value,
        consider_existing: document.getElementById('examGenConsiderExisting').checked
    };

    if (scope === 'university') {
        payload.scope_type = 'university';
    } else if (scope === 'school') {
        const schoolId = document.getElementById('examGenSchool').value;
        if (!schoolId) {
            safeToast('Please select a school', 'danger');
            previewContainer.innerHTML = '<div class="alert alert-danger">Please select a school first.</div>';
            return;
        }
        payload.school_id = parseInt(schoolId);
    } else if (scope === 'department') {
        const deptId = document.getElementById('examGenDepartment').value;
        if (!deptId) {
            safeToast('Please select a department', 'danger');
            previewContainer.innerHTML = '<div class="alert alert-danger">Please select a department first.</div>';
            return;
        }
        payload.department_id = parseInt(deptId);
    }

    try {
        const response = await authManager.authenticatedFetch('/api/timetables/generate/preview/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.message || 'Preview failed');
        }

        let statsHtml = `
            <div class="preview-stat"><span>Total Units:</span> ${data.total_units}</div>
            <div class="preview-stat"><span>Total Lecturers:</span> ${data.total_lecturers}</div>
            <div class="preview-stat"><span>Total Venues:</span> ${data.total_venues}</div>
        `;
        if (data.units_without_lecturer > 0) {
            statsHtml += `<div class="preview-stat warning"><span>Units without lecturer:</span> ${data.units_without_lecturer}</div>`;
        }

        let unitsHtml = '';
        (data.sample_units || []).forEach(u => {
            unitsHtml += `<div class="small mb-1">${escapeHtml(u.code)} - ${escapeHtml(u.name)}${!u.has_lecturer ? ' <span class="text-danger">(No lecturer)</span>' : ''}</div>`;
        });
        if (!unitsHtml) unitsHtml = '<div class="small">No units found</div>';

        let lecturersHtml = '';
        (data.sample_lecturers || []).forEach(l => {
            lecturersHtml += `<div class="small mb-1">${escapeHtml(l.name)} (${l.teachable_units} units)</div>`;
        });
        if (!lecturersHtml) lecturersHtml = '<div class="small">No lecturers found</div>';

        const messageHtml = `<div class="small">${escapeHtml(data.message)}</div>`;

        previewContainer.innerHTML = `
            <h5>Preview Data</h5>
            <div class="mb-2">${statsHtml}</div>
            <div class="row">
                <div class="col-md-6">
                    <strong>Sample Units (first 5)</strong>
                    <div class="sample-list">${unitsHtml}</div>
                </div>
                <div class="col-md-6">
                    <strong>Sample Lecturers (first 5)</strong>
                    <div class="sample-list">${lecturersHtml}</div>
                </div>
            </div>
            <div class="text-muted small mt-2">${messageHtml}</div>
        `;
    } catch (error) {
        previewContainer.innerHTML = `<div class="alert alert-danger">${error.message}</div>`;
        safeToast(error.message, 'danger');
    }
};

window.generateExamTimetable = async function() {
    const scope = document.getElementById('examGenScope').value;
    let payload = {
        semester: parseInt(document.getElementById('examGenSemester').value),
        academic_year: parseInt(document.getElementById('examGenAcademicYear').value),
        start_date: document.getElementById('examGenStartDate').value,
        end_date: document.getElementById('examGenEndDate').value,
        exam_type: document.getElementById('examGenType').value,
        algorithm: document.getElementById('examGenAlgorithm').value,
        consider_existing: document.getElementById('examGenConsiderExisting').checked
    };

    if (scope === 'university') {
        payload.scope_type = 'university';
    } else if (scope === 'school') {
        const schoolId = document.getElementById('examGenSchool').value;
        if (!schoolId) {
            safeToast('Please select a school', 'danger');
            return;
        }
        payload.school_id = parseInt(schoolId);
    } else if (scope === 'department') {
        const departmentId = document.getElementById('examGenDepartment').value;
        if (!departmentId) {
            safeToast('Please select a department', 'danger');
            return;
        }
        payload.department_id = parseInt(departmentId);
    } else {
        safeToast('Invalid scope selected', 'danger');
        return;
    }

    const btn = document.getElementById('examGenerateBtn');
    if (btn) {
        btn.disabled = true;
        btn.textContent = 'Generating...';
    }

    try {
        const response = await authManager.authenticatedFetch('/api/exams/generate/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const result = await response.json();
        if (!response.ok || !result.success) {
            throw new Error(result.message || 'Generation failed');
        }
        safeToast('Exam timetable generation started!', 'success');
        window.closeModal('examGenerationModal');
        if (typeof loadExamSchedule === 'function') loadExamSchedule();
    } catch (error) {
        safeToast(error.message, 'danger');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.textContent = 'Generate';
        }
    }
};

// Helper functions for exam generation scope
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
            schoolSelect.innerHTML += `<option value="${s.id}">${escapeHtml(s.name)}</option>`;
        });
    } catch (error) {
        console.error(error);
        schoolSelect.innerHTML = '<option value="">Error loading schools</option>';
        safeToast('Failed to load schools', 'danger');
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
            deptSelect.innerHTML += `<option value="${d.id}">${escapeHtml(d.name)} (${escapeHtml(d.school?.name || '')})</option>`;
        });
    } catch (error) {
        console.error(error);
        deptSelect.innerHTML = '<option value="">Error loading departments</option>';
        safeToast('Failed to load departments', 'danger');
    }
}

// ==================== CONFLICT MANAGEMENT ====================
window.checkVenueConflicts = function() {
    safeToast('Checking for venue conflicts...', 'info');
    setTimeout(() => {
        loadVenueConflictsPreview();
        safeToast('Conflicts check complete', 'success');
    }, 1000);
};

window.resolveConflict = function(conflictId) {
    window.currentConflictId = conflictId;
    const modal = document.getElementById('resolveConflictModal');
    if (!modal) return;
    modal.style.display = 'block';
    document.body.style.overflow = 'hidden';
    authManager.authenticatedFetch('/api/venues/')
        .then(res => res.json())
        .then(data => {
            const venues = data.results || data;
            const venueSelect = document.getElementById('alternativeVenue');
            venueSelect.innerHTML = '<option value="">Select alternative venue</option>';
            venues.forEach(v => {
                venueSelect.innerHTML += `<option value="${v.id}">${escapeHtml(v.name)} (Capacity: ${v.capacity})</option>`;
            });
        })
        .catch(err => console.error(err));
};

window.applyConflictResolution = function() {
    const option = document.getElementById('resolutionOption').value;
    const venue = document.getElementById('alternativeVenue').value;
    if (option === 'move_venue' && !venue) {
        safeToast('Please select an alternative venue', 'danger');
        return;
    }
    safeToast(`Resolution applied (${option})`, 'success');
    window.closeModal('resolveConflictModal');
    loadConflictsFull();
    loadVenueConflictsPreview();
};

window.resolveAllConflicts = function() {
    safeToast('Auto-resolve feature coming soon', 'info');
};

// ==================== REQUESTS ====================
window.approveRequest = function(requestId) {
    safeToast(`Request ${requestId} approved (demo)`, 'success');
    loadRequestsFull();
};
window.rejectRequest = function(requestId) {
    safeToast(`Request ${requestId} rejected (demo)`, 'warning');
    loadRequestsFull();
};

// ==================== DOWNLOADS ====================
window.downloadUniversityTimetable = async function(format) {
    try {
        const response = await authManager.authenticatedFetch(`/api/timetables/download/university/${format}/`);
        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.message || 'Download failed');
        }
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `university_timetables.${format}`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
        safeToast('Download started', 'success');
    } catch (error) {
        safeToast(error.message, 'danger');
    }
};

// ==================== CLASS DETAILS ====================
window.showClassDetails = async function(slotId) {
    try {
        const response = await authManager.authenticatedFetch(`/api/timetable-slots/${slotId}/`);
        if (!response.ok) throw new Error('Failed to fetch class details');
        const slot = await response.json();
        const modal = document.getElementById('classDetailsModal');
        if (!modal) return;
        const titleEl = modal.querySelector('.modal-title');
        const bodyEl = document.getElementById('classDetailsContent');
        if (titleEl) titleEl.textContent = `${slot.unit_code} – ${slot.unit_name}`;
        if (bodyEl) {
            bodyEl.innerHTML = `
                <p><strong>Lecturer:</strong> ${escapeHtml(slot.lecturer_name)}</p>
                <p><strong>Time:</strong> ${slot.day} ${slot.time_slot}</p>
                <p><strong>Venue:</strong> ${escapeHtml(slot.venue_name)}</p>
                <p><strong>Topic:</strong> ${escapeHtml(slot.topic || 'To be announced')}</p>
            `;
        }
        modal.style.display = 'block';
        document.body.style.overflow = 'hidden';
    } catch (error) {
        safeToast('Could not load class details', 'danger');
    }
};

window.addToCalendar = function() {
    const content = document.getElementById('classDetailsContent').innerText;
    const events = [{
        title: 'Class Session',
        start: '20260315T090000',
        end: '20260315T110000',
        location: 'Room 301',
        description: content
    }];
    downloadICS('class.ics', events);
    safeToast('Calendar file downloaded', 'success');
    window.closeModal('classDetailsModal');
};

function downloadICS(filename, events) {
    let ics = 'BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//UniSched AI//EN\n';
    events.forEach(e => {
        ics += 'BEGIN:VEVENT\n';
        ics += `SUMMARY:${e.title}\n`;
        ics += `DTSTART:${e.start}\n`;
        ics += `DTEND:${e.end}\n`;
        ics += `LOCATION:${e.location}\n`;
        ics += `DESCRIPTION:${e.description}\n`;
        ics += 'END:VEVENT\n';
    });
    ics += 'END:VCALENDAR';
    const blob = new Blob([ics], { type: 'text/calendar' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// ==================== UTILITY ====================
window.viewTimetableDetails = function(id) {
    window.location.href = `/timetable/${id}/`;
};
window.viewSchoolTimetables = function(schoolId) {
    window.location.href = `/timetable/?school=${schoolId}`;
};
window.viewDepartmentTimetables = function(deptId) {
    window.location.href = `/timetable/?department=${deptId}`;
};
window.refreshSchools = loadSchoolsFull;
window.refreshDepartments = loadDepartmentsFull;

// ==================== MAIN REFRESH ====================
window.refreshDashboard = function() {
    loadStats();
    loadSchoolsPreview();
    loadTimetableRequestsPreview();
    loadVenueConflictsPreview();
    loadSystemActivities();
    loadUpcomingEvents();
    loadLastGenerationTime();
};

// ==================== SECTION SWITCHING ====================
window.switchSection = function(sectionId) {
    document.querySelectorAll('.dashboard-section').forEach(s => s.classList.remove('active'));
    const section = document.getElementById(sectionId);
    if (section) section.classList.add('active');
    switch (sectionId) {
        case 'schools': loadSchoolsFull(); break;
        case 'departments': loadDepartmentsFull(); break;
        case 'timetables': loadTimetablesFull(); break;
        case 'requests': loadRequestsFull(); break;
        case 'conflicts': loadConflictsFull(); break;
        case 'generate': window.showGenerateTimetableModal(); break;
    }
};

// ==================== INITIALIZATION ====================
document.addEventListener('DOMContentLoaded', function() {
    if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
        window.location.href = '/login/';
        return;
    }
    refreshDashboard();

    // Set up exam generation scope change listener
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