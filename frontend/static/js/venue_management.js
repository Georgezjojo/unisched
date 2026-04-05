// ============================================
// Venue Management – Load, Filter, Add, Edit, Delete
// ============================================

console.log('venue_management.js loaded');

// Global variables
let allVenues = [];
let currentFilters = {
    search: '',
    type: '',
    school: ''
};

// ==================== INITIALIZATION ====================
document.addEventListener('DOMContentLoaded', () => {
    if (!document.getElementById('venuesGrid')) return; // not on venue page
    loadVenues();
    loadSchoolsForFilters();
    setupEventListeners();
});

function setupEventListeners() {
    const searchInput = document.getElementById('searchVenue');
    const typeFilter = document.getElementById('venueTypeFilter');
    const schoolFilter = document.getElementById('schoolFilter');

    if (searchInput) {
        searchInput.addEventListener('input', debounce(() => {
            currentFilters.search = searchInput.value.toLowerCase();
            applyFilters();
        }, 300));
    }
    if (typeFilter) {
        typeFilter.addEventListener('change', () => {
            currentFilters.type = typeFilter.value;
            applyFilters();
        });
    }
    if (schoolFilter) {
        schoolFilter.addEventListener('change', () => {
            currentFilters.school = schoolFilter.value;
            applyFilters();
        });
    }
}

// ==================== LOAD SCHOOLS ====================
async function loadSchoolsForFilters() {
    const filterSelect = document.getElementById('schoolFilter');
    const modalSelect = document.querySelector('select[name="school"]');
    if (!filterSelect && !modalSelect) return;

    try {
        const response = await authManager.authenticatedFetch('/api/schools/');
        if (!response.ok) throw new Error('Failed to load schools');
        const data = await response.json();
        const schools = data.results || (Array.isArray(data) ? data : []);

        // Populate filter dropdown
        if (filterSelect) {
            filterSelect.innerHTML = '<option value="">All Schools</option>';
            schools.forEach(school => {
                const option = document.createElement('option');
                option.value = school.id;
                option.textContent = school.name;
                filterSelect.appendChild(option);
            });
        }

        // Populate modal dropdown
        if (modalSelect) {
            modalSelect.innerHTML = '<option value="">Select School</option>';
            schools.forEach(school => {
                const option = document.createElement('option');
                option.value = school.id;
                option.textContent = school.name;
                modalSelect.appendChild(option);
            });
        }
    } catch (error) {
        console.error('Error loading schools:', error);
        if (filterSelect) filterSelect.innerHTML = '<option value="">Error loading schools</option>';
        if (modalSelect) modalSelect.innerHTML = '<option value="">Error loading schools</option>';
    }
}

// ==================== LOAD VENUES ====================
async function loadVenues() {
    const grid = document.getElementById('venuesGrid');
    if (!grid) return;

    grid.innerHTML = '<div class="text-center py-5"><div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div></div>';

    try {
        const response = await authManager.authenticatedFetch('/api/venues/');
        if (!response.ok) throw new Error('Failed to load venues');
        const data = await response.json();
        allVenues = data.results || (Array.isArray(data) ? data : []);
        applyFilters(); // will render
    } catch (error) {
        console.error('Error loading venues:', error);
        grid.innerHTML = '<p class="text-center text-danger">Failed to load venues. Please try again.</p>';
    }
}

// ==================== FILTERING ====================
function applyFilters() {
    let filtered = allVenues;

    if (currentFilters.search) {
        filtered = filtered.filter(v =>
            v.name.toLowerCase().includes(currentFilters.search) ||
            v.code.toLowerCase().includes(currentFilters.search)
        );
    }
    if (currentFilters.type) {
        filtered = filtered.filter(v => v.venue_type === currentFilters.type);
    }
    if (currentFilters.school) {
        filtered = filtered.filter(v => v.school == currentFilters.school);
    }

    renderVenues(filtered);
}

// ==================== RENDER VENUES ====================
function renderVenues(venues) {
    const grid = document.getElementById('venuesGrid');
    if (!grid) return;

    if (!venues || venues.length === 0) {
        grid.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">🏛️</div>
                <h5>No venues found</h5>
                <p class="text-muted">Click "Add Venue" to create your first venue.</p>
            </div>
        `;
        return;
    }

    let html = '';
    venues.forEach(venue => {
        // Determine shared badge
        const sharedBadge = venue.is_shared
            ? '<span class="badge bg-info text-white ms-2">Shared</span>'
            : '';
        html += `
            <div class="venue-card">
                <div class="venue-header">
                    <h5 class="mb-0">${escapeHtml(venue.name)} ${sharedBadge}</h5>
                    <span class="venue-code">${escapeHtml(venue.code)}</span>
                </div>
                <div class="venue-type">${(venue.venue_type || '').replace('_', ' ')}</div>
                <div class="venue-details">
                    <div class="venue-detail">
                        <span class="text-muted">Capacity:</span>
                        <strong>${venue.capacity}</strong>
                    </div>
                    <div class="venue-detail">
                        <span class="text-muted">Location:</span>
                        <span>${escapeHtml(venue.location)}</span>
                    </div>
                </div>
                <div class="venue-facilities">
                    ${venue.facilities ? venue.facilities.map(f => `<span class="facility-tag">${escapeHtml(f)}</span>`).join('') : ''}
                </div>
                <div class="venue-actions">
                    <button class="btn btn-sm btn-outline-primary" onclick="editVenue('${venue.id}')">Edit</button>
                    <button class="btn btn-sm btn-outline-danger" onclick="deleteVenue('${venue.id}')">Delete</button>
                </div>
            </div>
        `;
    });

    grid.innerHTML = html;
}

// ==================== MODAL FUNCTIONS ====================
window.showAddVenueModal = function() {
    const modal = document.getElementById('addVenueModal');
    if (modal) {
        modal.style.display = 'block';
        document.body.style.overflow = 'hidden';
        const form = document.getElementById('addVenueForm');
        if (form) form.reset();
        // Ensure school dropdown is populated (it should be from loadSchoolsForFilters)
        // Set shared checkbox default to false (unchecked)
        const sharedCheckbox = document.getElementById('isShared');
        if (sharedCheckbox) sharedCheckbox.checked = false;
    }
};

window.closeModal = function(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.style.display = 'none';
        document.body.style.overflow = 'auto';
    }
};

// ==================== SAVE VENUE ====================
window.saveVenue = async function() {
    const form = document.getElementById('addVenueForm');
    if (!validateForm(form)) return;

    const formData = new FormData(form);
    const data = Object.fromEntries(formData.entries());
    // Handle facilities array (multi-select checkboxes)
    const facilities = Array.from(form.querySelectorAll('input[name="facilities"]:checked')).map(cb => cb.value);
    data.facilities = facilities;
    data.capacity = parseInt(data.capacity);
    data.school = data.school || null;
    // Handle is_shared checkbox (default false if not present)
    data.is_shared = form.querySelector('#isShared') ? form.querySelector('#isShared').checked : false;

    const btn = document.querySelector('#addVenueModal .btn-primary');
    btn.disabled = true;
    btn.textContent = 'Saving...';

    try {
        const response = await authManager.authenticatedFetch('/api/venues/', {
            method: 'POST',
            body: JSON.stringify(data)
        });
        if (response.ok) {
            showToast('Venue added successfully', 'success');
            closeModal('addVenueModal');
            loadVenues(); // refresh list
        } else {
            const err = await response.json();
            showToast(err.error || 'Failed to add venue', 'danger');
        }
    } catch (error) {
        console.error('Error saving venue:', error);
        showToast('Network error', 'danger');
    } finally {
        btn.disabled = false;
        btn.textContent = 'Save Venue';
    }
};

// ==================== EDIT VENUE (placeholder) ====================
window.editVenue = function(id) {
    showToast('Edit functionality coming soon', 'info');
    // You can implement an edit modal similar to add
};

// ==================== DELETE VENUE ====================
window.deleteVenue = async function(id) {
    if (!confirm('Are you sure you want to delete this venue?')) return;

    try {
        const response = await authManager.authenticatedFetch(`/api/venues/${id}/`, {
            method: 'DELETE'
        });
        if (response.ok) {
            showToast('Venue deleted', 'success');
            loadVenues();
        } else {
            showToast('Failed to delete venue', 'danger');
        }
    } catch (error) {
        console.error('Error deleting venue:', error);
        showToast('Network error', 'danger');
    }
};

// ==================== UTILITIES ====================
function validateForm(form) {
    const required = form.querySelectorAll('[required]');
    for (let field of required) {
        if (!field.value.trim()) {
            showToast('Please fill in all required fields', 'danger');
            field.focus();
            return false;
        }
    }
    return true;
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}