// ============================================
// Timetable JavaScript (robust & recursion‑safe)
// Supports: student, lecturer, university_timetabler, admin
// ============================================

// --- Safe helpers (no global overrides) ---
function safeEscapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function safeShowMessage(message, type = 'info') {
    try {
        if (typeof window.showToast === 'function') {
            window.showToast(message, type);
        } else {
            alert(`[${type.toUpperCase()}] ${message}`);
        }
    } catch (e) {
        alert(`[${type.toUpperCase()}] ${message}`);
    }
}

// --- Global variables ---
let currentView = 'week';
let currentWeek = 1;
let currentDay = 'monday';
let currentTimetableSlots = [];   // flat array of slots
let currentTimetableId = null;    // for admin/university timetabler

// --- Helper: get auth token ---
function getAuthToken() {
    if (typeof authManager !== 'undefined' && authManager.token) {
        return authManager.token;
    }
    return localStorage.getItem('access_token');
}

function getUserRole() {
    if (typeof authManager !== 'undefined') {
        if (authManager.user && authManager.user.role) {
            return authManager.user.role;
        }
        if (authManager.getUser) {
            const user = authManager.getUser();
            if (user && user.role) return user.role;
        }
    }
    const role = localStorage.getItem('user_role');
    if (role) return role;
    return null;
}

// --- API fetch with token ---
async function authenticatedFetch(url, options = {}) {
    const token = getAuthToken();
    if (!token) {
        throw new Error('No authentication token');
    }
    const headers = {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
        ...options.headers
    };
    return fetch(url, { ...options, headers });
}

// --- Extract timetable ID from URL (if present) ---
function getTimetableIdFromUrl() {
    const match = window.location.pathname.match(/\/timetable\/([^\/]+)\/?/);
    return match ? match[1] : null;
}

// --- Load timetable list for admin/university timetabler ---
async function loadTimetableList() {
    const container = document.getElementById('timetableView');
    if (!container) return;

    container.innerHTML = '<div class="text-center py-5"><div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div></div>';

    try {
        const response = await authenticatedFetch('/api/timetables/');
        if (!response.ok) throw new Error('Failed to load timetables');
        const data = await response.json();
        const timetables = data.results || data;

        if (!timetables.length) {
            container.innerHTML = '<div class="empty-timetable"><div class="empty-icon">📅</div><h3>No timetables found</h3><p class="text-muted">No timetables have been generated yet.</p></div>';
            return;
        }

        let html = '<div class="row">';
        timetables.forEach(tt => {
            html += `
                <div class="col-md-6 col-lg-4 mb-3">
                    <div class="card h-100">
                        <div class="card-body">
                            <h5 class="card-title">${safeEscapeHtml(tt.name)}</h5>
                            <p class="card-text">Semester ${tt.semester} – ${tt.academic_year}<br>
                            School: ${safeEscapeHtml(tt.school?.name || 'N/A')}<br>
                            Status: <span class="badge bg-${tt.status === 'published' ? 'success' : 'warning'}">${tt.status}</span></p>
                            <a href="/timetable/${tt.id}/" class="btn btn-sm btn-primary">View Timetable</a>
                        </div>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        container.innerHTML = html;
    } catch (error) {
        console.error('Error loading timetable list:', error);
        container.innerHTML = '<div class="empty-timetable"><div class="empty-icon">⚠️</div><h3>Error loading timetables</h3><p class="text-muted">Please try again later.</p></div>';
        safeShowMessage('Failed to load timetables', 'danger');
    }
}

// --- Load specific timetable slots (by ID) ---
async function loadSpecificTimetable(timetableId) {
    const container = document.getElementById('timetableView');
    if (!container) return;

    container.innerHTML = '<div class="text-center py-5"><div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div></div>';

    try {
        const slotsResponse = await authenticatedFetch(`/api/timetable-slots/?timetable_id=${timetableId}`);
        if (!slotsResponse.ok) throw new Error('Failed to load timetable slots');
        const slotsData = await slotsResponse.json();
        const slots = slotsData.results || slotsData;

        if (!slots.length) {
            showEmptyState(container);
            currentTimetableSlots = [];
            renderTimetable();
            return;
        }

        currentTimetableSlots = slots.map(slot => ({
            slot_id: slot.slot_id,
            day: slot.day,
            time_slot: slot.time_slot,
            unit_code: slot.unit_code,
            unit_name: slot.unit_name,
            lecturer_name: slot.lecturer_name,
            venue_name: slot.venue_name,
            topic: slot.topic || '',
            week: slot.week_number
        }));

        const weeks = [...new Set(currentTimetableSlots.map(s => s.week))];
        if (weeks.length) {
            const minWeek = Math.min(...weeks);
            const maxWeek = Math.max(...weeks);
            if (currentWeek < minWeek) currentWeek = minWeek;
            if (currentWeek > maxWeek) currentWeek = maxWeek;
            window._timetableMaxWeek = maxWeek;
        }

        currentTimetableSlots = currentTimetableSlots.filter(s => s.week === currentWeek);
        renderTimetable();

        const weekEl = document.getElementById('currentWeek');
        if (weekEl) weekEl.textContent = `Week ${currentWeek}`;

        // Override changeWeek to respect maxWeek
        const originalChangeWeek = window.changeWeek;
        window.changeWeek = function(delta) {
            let newWeek = currentWeek + delta;
            const maxWeek = window._timetableMaxWeek || 14;
            if (newWeek < 1) newWeek = 1;
            if (newWeek > maxWeek) newWeek = maxWeek;
            if (newWeek !== currentWeek) {
                currentWeek = newWeek;
                if (window._fullTimetableSlots) {
                    currentTimetableSlots = window._fullTimetableSlots.filter(s => s.week === currentWeek);
                } else {
                    loadSpecificTimetable(timetableId);
                    return;
                }
                renderTimetable();
                const weekEl = document.getElementById('currentWeek');
                if (weekEl) weekEl.textContent = `Week ${currentWeek}`;
            } else {
                safeShowMessage(`Already at ${delta > 0 ? 'last' : 'first'} week`, 'info');
            }
        };

        window._fullTimetableSlots = [...currentTimetableSlots];
        currentTimetableSlots = window._fullTimetableSlots.filter(s => s.week === currentWeek);

    } catch (error) {
        console.error('Error loading specific timetable:', error);
        container.innerHTML = '<div class="empty-timetable"><div class="empty-icon">⚠️</div><h3>Error loading timetable</h3><p class="text-muted">Please try again later.</p></div>';
        safeShowMessage('Failed to load timetable', 'danger');
    }
}

// --- Main load dispatcher ---
async function loadTimetable() {
    const role = getUserRole();
    const timetableId = getTimetableIdFromUrl();

    if (role === 'university_timetabler' || role === 'admin') {
        if (timetableId) {
            currentTimetableId = timetableId;
            await loadSpecificTimetable(timetableId);
        } else {
            await loadTimetableList();
        }
        return;
    }

    const container = document.getElementById('timetableView');
    if (!container) return;

    container.innerHTML = '<div class="text-center py-5"><div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div></div>';

    const token = getAuthToken();
    if (!token) {
        container.innerHTML = '<p class="text-center">Please <a href="/login/">login</a> to view your timetable.</p>';
        return;
    }

    let endpoint = '';
    if (role === 'student') {
        endpoint = '/api/timetables/student/';
    } else if (role === 'lecturer') {
        endpoint = '/api/timetables/lecturer/';
    } else {
        container.innerHTML = '<p class="text-center text-danger">Invalid user role for timetable.</p>';
        return;
    }

    try {
        const response = await authenticatedFetch(endpoint);
        if (response.ok) {
            const data = await response.json();
            processApiResponse(data, role);
        } else if (response.status === 404) {
            showEmptyState(container);
            currentTimetableSlots = [];
            renderTimetable();
        } else {
            const errorText = await response.text();
            container.innerHTML = `<p class="text-center text-danger">Failed to load timetable: ${errorText}</p>`;
            safeShowMessage('Failed to load timetable', 'danger');
        }
    } catch (error) {
        console.error('Error loading timetable:', error);
        container.innerHTML = '<p class="text-center text-danger">Network error. Please try again.</p>';
        safeShowMessage('Network error', 'danger');
    }
}

// --- Process API response (student/lecturer) ---
function processApiResponse(data, role) {
    let slots = [];

    if (data.success === false) {
        currentTimetableSlots = [];
        renderTimetable();
        return;
    }

    const timetableObj = data.timetable || data;
    if (!timetableObj) {
        currentTimetableSlots = [];
        renderTimetable();
        return;
    }

    if (role === 'student' && timetableObj.slots_by_day) {
        for (const [day, daySlots] of Object.entries(timetableObj.slots_by_day)) {
            for (const slot of daySlots) {
                slots.push({
                    slot_id: slot.slot_id,
                    day: day,
                    time_slot: slot.time_slot,
                    unit_code: slot.unit_code,
                    unit_name: slot.unit_name,
                    lecturer_name: slot.lecturer_name,
                    venue_name: slot.venue_name,
                    topic: slot.topic || '',
                    week: slot.week_number
                });
            }
        }
    } else if (role === 'lecturer' && timetableObj.slots_by_week) {
        for (const [weekStr, weekData] of Object.entries(timetableObj.slots_by_week)) {
            const week = parseInt(weekStr);
            for (const [day, daySlots] of Object.entries(weekData)) {
                for (const slot of daySlots) {
                    slots.push({
                        slot_id: slot.slot_id,
                        day: day,
                        time_slot: slot.time_slot,
                        unit_code: slot.unit_code,
                        unit_name: slot.unit_name,
                        lecturer_name: slot.lecturer_name,
                        venue_name: slot.venue_name,
                        topic: slot.topic || '',
                        week: week
                    });
                }
            }
        }
    } else if (Array.isArray(data.slots)) {
        for (const slot of data.slots) {
            slots.push({
                slot_id: slot.slot_id,
                day: slot.day,
                time_slot: slot.time_slot,
                unit_code: slot.unit_code,
                unit_name: slot.unit_name,
                lecturer_name: slot.lecturer_name,
                venue_name: slot.venue_name,
                topic: slot.topic || '',
                week: slot.week_number
            });
        }
    }

    currentTimetableSlots = slots.filter(s => s.week === currentWeek);
    renderTimetable();
}

// --- Render dispatcher ---
function renderTimetable() {
    const container = document.getElementById('timetableView');
    if (!container) return;

    if (!currentTimetableSlots.length) {
        showEmptyState(container);
        return;
    }

    switch (currentView) {
        case 'week':
            renderWeekView(container);
            break;
        case 'day':
            renderDayView(container);
            break;
        case 'list':
            renderListView(container);
            break;
        default:
            renderWeekView(container);
    }
}

// --- Week view (uses CSS classes from timetable.html) ---
function renderWeekView(container) {
    const timeSlots = ['07:00-09:00', '09:00-11:00', '11:00-13:00', '13:00-15:00', '15:00-17:00', '17:00-19:00'];
    const days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'];
    const dayLabels = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];

    let html = '<div class="timetable-week">';
    // Header row
    html += '<div class="timetable-header">Time</div>';
    dayLabels.forEach(day => {
        html += `<div class="timetable-header">${day}</div>`;
    });

    timeSlots.forEach(timeSlot => {
        html += `<div class="timetable-time">${timeSlot}</div>`;
        days.forEach(day => {
            const slot = currentTimetableSlots.find(s => s.day === day && s.time_slot === timeSlot);
            if (slot) {
                html += `
                    <div class="timetable-cell has-class">
                        <div class="class-block" onclick="window.showClassDetailsById('${slot.slot_id}')">
                            <div class="class-code">${safeEscapeHtml(slot.unit_code)}</div>
                            <div class="class-venue">${safeEscapeHtml(slot.venue_name)}</div>
                        </div>
                    </div>
                `;
            } else {
                html += '<div class="timetable-cell"></div>';
            }
        });
    });
    html += '</div>';
    container.innerHTML = html;

    const weekEl = document.getElementById('currentWeek');
    if (weekEl) weekEl.textContent = `Week ${currentWeek}`;
}

// --- Day view (uses CSS classes from timetable.html) ---
function renderDayView(container) {
    const timeSlots = ['07:00-09:00', '09:00-11:00', '11:00-13:00', '13:00-15:00', '15:00-17:00', '17:00-19:00'];
    let html = '<div class="timetable-day">';
    timeSlots.forEach(timeSlot => {
        const slot = currentTimetableSlots.find(s => s.day === currentDay && s.time_slot === timeSlot);
        html += '<div class="day-slot">';
        html += `<div class="slot-time">${timeSlot}</div>`;
        if (slot) {
            html += `
                <div class="slot-details" onclick="window.showClassDetailsById('${slot.slot_id}')">
                    <div><strong>${safeEscapeHtml(slot.unit_code)}</strong> – ${safeEscapeHtml(slot.unit_name)}</div>
                    <div class="text-muted small">${safeEscapeHtml(slot.venue_name)} • ${safeEscapeHtml(slot.lecturer_name)}</div>
                </div>
            `;
        } else {
            html += '<div class="slot-details text-muted">No class scheduled</div>';
        }
        html += '</div>';
    });
    html += '</div>';
    container.innerHTML = html;

    const dayEl = document.getElementById('currentDay');
    if (dayEl) dayEl.textContent = currentDay.charAt(0).toUpperCase() + currentDay.slice(1);
}

// --- List view (uses CSS classes from timetable.html) ---
function renderListView(container) {
    const sorted = [...currentTimetableSlots].sort((a,b) => {
        const order = { 'monday':1, 'tuesday':2, 'wednesday':3, 'thursday':4, 'friday':5 };
        if (order[a.day] !== order[b.day]) return order[a.day] - order[b.day];
        return a.time_slot.localeCompare(b.time_slot);
    });

    let html = '<div class="timetable-list">';
    for (const slot of sorted) {
        html += `
            <div class="list-item" onclick="window.showClassDetailsById('${slot.slot_id}')">
                <div class="list-day">${slot.day.charAt(0).toUpperCase() + slot.day.slice(1)}</div>
                <div class="list-time">${slot.time_slot}</div>
                <div class="list-course"><strong>${safeEscapeHtml(slot.unit_code)}</strong> - ${safeEscapeHtml(slot.unit_name)}</div>
                <div class="list-venue">${safeEscapeHtml(slot.venue_name)}</div>
            </div>
        `;
    }
    html += '</div>';
    container.innerHTML = html;
}

// --- Empty state (uses CSS classes from timetable.html) ---
function showEmptyState(container) {
    container.innerHTML = `
        <div class="empty-timetable">
            <div class="empty-icon">📅</div>
            <h3>No classes scheduled</h3>
            <p class="text-muted">Your timetable will appear here once classes are scheduled.</p>
        </div>
    `;
}

// --- Show class details (handles 404 gracefully) ---
window.showClassDetailsById = async function(slotId) {
    // First try to find the slot in the locally loaded data
    let slot = currentTimetableSlots.find(s => s.slot_id === slotId);
    
    if (!slot) {
        // If not found locally, fetch from API
        try {
            const response = await authenticatedFetch(`/api/timetable-slots/${slotId}/`);
            if (!response.ok) {
                if (response.status === 404) {
                    safeShowMessage('Class details not found. It may have been removed or is not available.', 'warning');
                } else {
                    safeShowMessage('Failed to load class details.', 'danger');
                }
                return;
            }
            const apiSlot = await response.json();
            slot = {
                slot_id: apiSlot.slot_id,
                day: apiSlot.day,
                time_slot: apiSlot.time_slot,
                unit_code: apiSlot.unit_code,
                unit_name: apiSlot.unit_name,
                lecturer_name: apiSlot.lecturer_name,
                venue_name: apiSlot.venue_name,
                topic: apiSlot.topic || ''
            };
        } catch (error) {
            console.error('Error fetching class details:', error);
            safeShowMessage('Could not load class details due to network error.', 'danger');
            return;
        }
    }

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
        const msg = `${slot.unit_code}: ${slot.unit_name}\nLecturer: ${slot.lecturer_name}\nTime: ${slot.day} ${slot.time_slot}\nVenue: ${slot.venue_name}\nTopic: ${slot.topic || 'To be announced'}`;
        safeShowMessage(msg, 'info');
    }
};

// --- Close modal ---
window.closeModal = function(modalId = 'classDetailsModal') {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.style.display = 'none';
        document.body.style.overflow = '';
    }
};

// --- Switch view ---
window.switchTimetableView = function(view) {
    currentView = view;
    document.querySelectorAll('[data-view]').forEach(btn => {
        if (btn.dataset.view === view) {
            btn.classList.add('active');
        } else {
            btn.classList.remove('active');
        }
    });
    updateNavVisibility();
    renderTimetable();
};

function updateNavVisibility() {
    const weekNav = document.getElementById('weekNav');
    const dayNav = document.getElementById('dayNav');
    if (weekNav) weekNav.style.display = currentView === 'week' ? 'flex' : 'none';
    if (dayNav) dayNav.style.display = currentView === 'day' ? 'flex' : 'none';
}

// --- Week navigation ---
window.changeWeek = function(delta) {
    let newWeek = currentWeek + delta;
    if (newWeek < 1) newWeek = 1;
    if (newWeek > 14) newWeek = 14;
    if (newWeek !== currentWeek) {
        currentWeek = newWeek;
        const role = getUserRole();
        if (role === 'student' || role === 'lecturer') {
            loadTimetable();
        } else {
            if (window._fullTimetableSlots) {
                currentTimetableSlots = window._fullTimetableSlots.filter(s => s.week === currentWeek);
                renderTimetable();
                const weekEl = document.getElementById('currentWeek');
                if (weekEl) weekEl.textContent = `Week ${currentWeek}`;
            } else if (currentTimetableId) {
                loadSpecificTimetable(currentTimetableId);
            } else {
                loadTimetable();
            }
        }
    } else {
        safeShowMessage(`Already at ${delta > 0 ? 'last' : 'first'} week`, 'info');
    }
};

// --- Day navigation ---
window.changeDay = function(delta) {
    const days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'];
    let idx = days.indexOf(currentDay);
    let newIdx = idx + delta;
    if (newIdx >= 0 && newIdx < days.length) {
        currentDay = days[newIdx];
        renderTimetable();
    } else {
        safeShowMessage('No more days in this direction', 'info');
    }
};

// --- Initialize on DOM ready ---
document.addEventListener('DOMContentLoaded', function() {
    // View buttons
    document.querySelectorAll('[data-view]').forEach(btn => {
        btn.removeEventListener('click', window._viewHandler);
        window._viewHandler = function(e) {
            window.switchTimetableView(this.dataset.view);
        };
        btn.addEventListener('click', window._viewHandler);
    });

    // Week navigation buttons
    const prevWeekBtn = document.getElementById('prevWeek');
    const nextWeekBtn = document.getElementById('nextWeek');
    if (prevWeekBtn) {
        prevWeekBtn.replaceWith(prevWeekBtn.cloneNode(true));
        document.getElementById('prevWeek')?.addEventListener('click', () => window.changeWeek(-1));
    }
    if (nextWeekBtn) {
        nextWeekBtn.replaceWith(nextWeekBtn.cloneNode(true));
        document.getElementById('nextWeek')?.addEventListener('click', () => window.changeWeek(1));
    }

    // Day navigation buttons
    const prevDayBtn = document.getElementById('prevDay');
    const nextDayBtn = document.getElementById('nextDay');
    if (prevDayBtn) {
        prevDayBtn.replaceWith(prevDayBtn.cloneNode(true));
        document.getElementById('prevDay')?.addEventListener('click', () => window.changeDay(-1));
    }
    if (nextDayBtn) {
        nextDayBtn.replaceWith(nextDayBtn.cloneNode(true));
        document.getElementById('nextDay')?.addEventListener('click', () => window.changeDay(1));
    }

    updateNavVisibility();
    loadTimetable();
});