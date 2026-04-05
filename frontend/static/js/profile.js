// ============================================
// Profile Edit – Drag & Drop Image Upload
// ============================================

console.log('profile.js loaded');

let currentProfilePictureUrl = null; // original picture URL from server
let originalFirstName = '';
let originalLastName = '';

// Toast fallback
if (typeof window.showToast !== 'function') {
    window.showToast = function(message, type = 'info') {
        const container = document.getElementById('toastContainer');
        if (container) {
            const toast = document.createElement('div');
            toast.className = `toast toast-${type}`;
            toast.innerHTML = `
                <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'danger' ? 'exclamation-circle' : 'info-circle'} me-2"></i>
                <span>${escapeHtml(message)}</span>
                <button class="toast-close" onclick="this.parentElement.remove()">&times;</button>
            `;
            container.appendChild(toast);
            setTimeout(() => toast.remove(), 5000);
        } else {
            console.log(`Toast [${type}]: ${message}`);
            alert(message);
        }
    };
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

document.addEventListener('DOMContentLoaded', () => {
    if (!document.getElementById('editProfileForm')) return; // not on profile edit page

    loadUserData();
    setupDragAndDrop();
    setupEventListeners();
});

function setupDragAndDrop() {
    const dropzone = document.getElementById('dropzone');
    if (!dropzone) return;

    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ['dragenter', 'dragover'].forEach(eventName => {
        dropzone.addEventListener(eventName, highlight, false);
    });
    ['dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, unhighlight, false);
    });

    function highlight() {
        dropzone.classList.add('is-dragover');
    }
    function unhighlight() {
        dropzone.classList.remove('is-dragover');
    }

    dropzone.addEventListener('drop', handleDrop, false);
}

function handleDrop(e) {
    const dt = e.dataTransfer;
    const files = dt.files;
    if (files.length) {
        const file = files[0];
        if (file.type.startsWith('image/')) {
            document.getElementById('profilePicture').files = files;
            previewImage(file);
        } else {
            showToast('Please drop an image file.', 'warning');
        }
    }
}

function setupEventListeners() {
    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('profilePicture');
    if (dropzone && fileInput) {
        dropzone.addEventListener('click', () => fileInput.click());
    }

    if (fileInput) {
        fileInput.addEventListener('change', (e) => {
            if (e.target.files && e.target.files[0]) {
                previewImage(e.target.files[0]);
            }
        });
    }

    const form = document.getElementById('editProfileForm');
    if (form) {
        form.addEventListener('submit', saveProfile);
    }
}

// ==================== LOAD USER DATA ====================
async function loadUserData() {
    if (!authManager.isAuthenticated()) {
        window.location.href = '/login/';
        return;
    }

    try {
        const response = await authManager.authenticatedFetch('/api/users/profile/');
        if (!response.ok) throw new Error('Failed to load profile');

        const data = await response.json();

        originalFirstName = data.first_name || '';
        originalLastName = data.last_name || '';

        document.getElementById('firstName').value = originalFirstName;
        document.getElementById('lastName').value = originalLastName;
        document.getElementById('email').value = data.email || '';
        document.getElementById('phone').value = data.phone_number || '';

        if (data.role === 'student') {
            const admissionField = document.getElementById('admissionField');
            if (admissionField) {
                admissionField.style.display = 'block';
                document.getElementById('admission').value = data.admission_number || '-';
            }
        }

        const preview = document.getElementById('profilePreview');
        const removeBtn = document.getElementById('removePictureBtn');
        if (data.profile_picture) {
            currentProfilePictureUrl = data.profile_picture;
            preview.style.backgroundImage = `url('${data.profile_picture}')`;
            preview.textContent = '';
            if (removeBtn) removeBtn.style.display = 'inline-block';
        } else {
            currentProfilePictureUrl = null;
            const initials = (data.first_name?.charAt(0) || '') + (data.last_name?.charAt(0) || '');
            preview.textContent = initials || 'U';
            preview.style.backgroundImage = '';
            if (removeBtn) removeBtn.style.display = 'none';
        }

        const loading = document.getElementById('initialLoading');
        if (loading) loading.style.display = 'none';
        const formCard = document.getElementById('profileFormCard');
        if (formCard) formCard.style.display = 'block';
    } catch (error) {
        console.error('Error loading user data:', error);
        showToast('Failed to load profile data. Please refresh.', 'error');
        const loading = document.getElementById('initialLoading');
        if (loading) loading.style.display = 'none';
        const formCard = document.getElementById('profileFormCard');
        if (formCard) formCard.style.display = 'block';
    }
}

// ==================== IMAGE PREVIEW ====================
function previewImage(file) {
    const reader = new FileReader();
    const preview = document.getElementById('profilePreview');
    const removeBtn = document.getElementById('removePictureBtn');

    reader.onload = function(e) {
        preview.style.backgroundImage = `url('${e.target.result}')`;
        preview.textContent = '';
        if (removeBtn) removeBtn.style.display = 'inline-block';
    };
    reader.readAsDataURL(file);
}

// ==================== REMOVE PICTURE (UI only) ====================
window.removeProfilePicture = function() {
    const preview = document.getElementById('profilePreview');
    const fileInput = document.getElementById('profilePicture');
    const removeBtn = document.getElementById('removePictureBtn');

    fileInput.value = '';
    const firstName = document.getElementById('firstName').value;
    const lastName = document.getElementById('lastName').value;
    const initials = (firstName?.charAt(0) || '') + (lastName?.charAt(0) || '');
    preview.textContent = initials || 'U';
    preview.style.backgroundImage = '';
    if (removeBtn) removeBtn.style.display = 'none';
    // Note: this only clears the UI; the old picture will remain on the server
    // because we are not sending a delete request. To delete, user must upload a new picture.
};

// ==================== SAVE PROFILE ====================
async function saveProfile(event) {
    event.preventDefault();

    if (!authManager.isAuthenticated()) {
        window.location.href = '/login/';
        return;
    }

    const formData = new FormData();
    formData.append('first_name', document.getElementById('firstName').value.trim());
    formData.append('last_name', document.getElementById('lastName').value.trim());
    formData.append('phone_number', document.getElementById('phone').value.trim() || '');

    const fileInput = document.getElementById('profilePicture');
    if (fileInput.files.length > 0) {
        formData.append('profile_picture', fileInput.files[0]);
    }
    // If no new file, we do NOT send profile_picture, so the backend keeps the existing one.
    // (To delete the picture, the backend would need a separate endpoint.)

    const saveBtn = document.getElementById('saveBtn');
    saveBtn.disabled = true;
    saveBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Saving...';

    try {
        const token = localStorage.getItem('access_token');
        const response = await fetch('/api/users/profile/', {
            method: 'PATCH',   // or PUT; the backend serializer supports partial updates
            headers: {
                'Authorization': `Bearer ${token}`
                // Do NOT set Content-Type – browser sets it with boundary for FormData
            },
            body: formData
        });

        if (response.ok) {
            const updatedUser = await response.json();
            // Update stored user info
            if (authManager.saveUserToStorage) {
                authManager.saveUserToStorage(updatedUser);
            } else {
                localStorage.setItem('user', JSON.stringify(updatedUser));
                localStorage.setItem('user_role', updatedUser.role);
                localStorage.setItem('user_name', `${updatedUser.first_name || ''} ${updatedUser.last_name || ''}`.trim());
            }
            showToast('Profile updated successfully', 'success');
            setTimeout(() => {
                window.location.href = '/profile/';
            }, 1500);
        } else {
            const errorData = await response.json().catch(() => ({ detail: 'Update failed' }));
            showToast(errorData.detail || 'Failed to update profile', 'error');
            saveBtn.disabled = false;
            saveBtn.innerHTML = '<i class="fas fa-save me-2"></i>Save Changes';
        }
    } catch (error) {
        console.error('Error saving profile:', error);
        showToast('Network error. Please try again.', 'error');
        saveBtn.disabled = false;
        saveBtn.innerHTML = '<i class="fas fa-save me-2"></i>Save Changes';
    }
}