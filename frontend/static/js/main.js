// ============================================
// Main Application JavaScript (supplemental UI utilities)
// ============================================

document.addEventListener('DOMContentLoaded', () => {
    initTooltips();
    initModals();
    initFormValidation();
    initMobileMenu(); // fallback for base's menu toggle
    initFullscreenToggle();
    initThemeToggle();

    // Load saved theme
    loadSavedTheme();
});

// ==================== TOOLTIPS ====================
function initTooltips() {
    document.querySelectorAll('[data-toggle="tooltip"]').forEach(el => {
        el.addEventListener('mouseenter', e => {
            const text = el.getAttribute('title') || el.dataset.tooltip;
            if (!text) return;
            const tooltip = document.createElement('div');
            tooltip.className = 'custom-tooltip';
            tooltip.textContent = text;
            tooltip.style.position = 'fixed';
            tooltip.style.background = 'var(--dark)';
            tooltip.style.color = 'white';
            tooltip.style.padding = '4px 8px';
            tooltip.style.borderRadius = '4px';
            tooltip.style.fontSize = '12px';
            tooltip.style.zIndex = '9999';
            document.body.appendChild(tooltip);
            const rect = el.getBoundingClientRect();
            tooltip.style.left = rect.left + (rect.width / 2) - (tooltip.offsetWidth / 2) + 'px';
            tooltip.style.top = rect.top - tooltip.offsetHeight - 8 + 'px';
            el._tooltip = tooltip;
        });
        el.addEventListener('mouseleave', () => {
            if (el._tooltip) {
                el._tooltip.remove();
                delete el._tooltip;
            }
        });
    });
}

// ==================== MODALS (fallback – safe, no recursion) ====================
function initModals() {
    // Open modal buttons (only if not already handled by data-toggle)
    document.querySelectorAll('[data-toggle="modal"]').forEach(btn => {
        // Avoid duplicate listeners
        if (btn.hasAttribute('data-modal-initialized')) return;
        btn.setAttribute('data-modal-initialized', 'true');
        btn.addEventListener('click', e => {
            e.preventDefault();
            const target = btn.getAttribute('data-target') || btn.getAttribute('href');
            if (!target) return;
            const modal = document.querySelector(target);
            if (modal) {
                modal.style.display = 'block';
                document.body.style.overflow = 'hidden';
            }
        });
    });

    // Close buttons (use existing window.closeModal if available)
    document.querySelectorAll('.close-modal, .modal-overlay, .modal .btn-secondary[data-dismiss="modal"]').forEach(el => {
        if (el.hasAttribute('data-close-initialized')) return;
        el.setAttribute('data-close-initialized', 'true');
        el.addEventListener('click', e => {
            const modal = e.target.closest('.modal');
            if (modal) {
                // Use global closeModal if defined, else fallback
                if (typeof window.closeModal === 'function') {
                    window.closeModal(modal.id);
                } else {
                    modal.style.display = 'none';
                    document.body.style.overflow = 'auto';
                }
            }
        });
    });

    // Escape key handling (use global if available, but we'll add a safe one)
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape') {
            const modal = document.querySelector('.modal[style*="display: block"]');
            if (modal) {
                if (typeof window.closeModal === 'function') {
                    window.closeModal(modal.id);
                } else {
                    modal.style.display = 'none';
                    document.body.style.overflow = 'auto';
                }
            }
        }
    });
}

// ==================== FORM VALIDATION ====================
function initFormValidation() {
    document.querySelectorAll('form[data-validate]').forEach(form => {
        form.addEventListener('submit', e => {
            if (!validateForm(form)) e.preventDefault();
        });

        form.querySelectorAll('input[required], select[required], textarea[required]').forEach(field => {
            field.addEventListener('blur', () => validateField(field));
            field.addEventListener('input', () => clearFieldError(field));
        });
    });
}

function validateForm(form) {
    let isValid = true;
    form.querySelectorAll('[required]').forEach(field => {
        if (!validateField(field)) isValid = false;
    });

    // Email format
    form.querySelectorAll('input[type="email"]').forEach(field => {
        if (field.value && !isValidEmail(field.value)) {
            showFieldError(field, 'Please enter a valid email address');
            isValid = false;
        }
    });

    // Password confirmation
    const pwd = form.querySelector('input[name="password"]');
    const pwd2 = form.querySelector('input[name="confirm_password"]');
    if (pwd && pwd2 && pwd.value !== pwd2.value) {
        showFieldError(pwd2, 'Passwords do not match');
        isValid = false;
    }

    return isValid;
}

function validateField(field) {
    if (field.hasAttribute('required') && !field.value.trim()) {
        showFieldError(field, 'This field is required');
        return false;
    }
    if (field.type === 'email' && field.value && !isValidEmail(field.value)) {
        showFieldError(field, 'Please enter a valid email address');
        return false;
    }
    if (field.hasAttribute('pattern')) {
        const pattern = new RegExp(field.getAttribute('pattern'));
        if (!pattern.test(field.value)) {
            const msg = field.getAttribute('data-pattern-error') || 'Invalid format';
            showFieldError(field, msg);
            return false;
        }
    }
    clearFieldError(field);
    return true;
}

function showFieldError(field, message) {
    clearFieldError(field);
    const error = document.createElement('div');
    error.className = 'field-error text-danger small mt-1';
    error.textContent = message;
    field.parentNode.appendChild(error);
    field.classList.add('is-invalid');
}

function clearFieldError(field) {
    field.parentNode.querySelectorAll('.field-error').forEach(e => e.remove());
    field.classList.remove('is-invalid');
}

function isValidEmail(email) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

// ==================== MOBILE MENU (fallback) ====================
function initMobileMenu() {
    const menuBtn = document.querySelector('.mobile-menu-btn, #menuToggle');
    const sidebar = document.querySelector('.sidebar');
    const overlay = document.querySelector('.sidebar-overlay');

    if (menuBtn && sidebar) {
        menuBtn.addEventListener('click', () => {
            sidebar.classList.toggle('mobile-show');
            if (overlay) overlay.classList.toggle('active');
        });
    }

    if (overlay) {
        overlay.addEventListener('click', () => {
            overlay.classList.remove('active');
            if (sidebar) sidebar.classList.remove('mobile-show');
        });
    }
}

// ==================== FULLSCREEN TOGGLE ====================
function initFullscreenToggle() {
    const btn = document.getElementById('fullscreenToggle');
    if (btn) {
        btn.addEventListener('click', toggleFullscreen);
    }
}

function toggleFullscreen() {
    if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen();
    } else {
        if (document.exitFullscreen) {
            document.exitFullscreen();
        }
    }
}

// ==================== THEME TOGGLE ====================
function initThemeToggle() {
    const btn = document.getElementById('themeToggle');
    if (btn) {
        btn.addEventListener('click', toggleTheme);
    }
}

function toggleTheme() {
    document.body.classList.toggle('dark-mode');
    const themeIcon = document.getElementById('themeToggle')?.querySelector('i');
    if (themeIcon) {
        if (document.body.classList.contains('dark-mode')) {
            themeIcon.classList.remove('fa-moon');
            themeIcon.classList.add('fa-sun');
        } else {
            themeIcon.classList.remove('fa-sun');
            themeIcon.classList.add('fa-moon');
        }
    }
    localStorage.setItem('theme', document.body.classList.contains('dark-mode') ? 'dark' : 'light');
}

function loadSavedTheme() {
    const saved = localStorage.getItem('theme');
    if (saved === 'dark') {
        document.body.classList.add('dark-mode');
        const themeIcon = document.getElementById('themeToggle')?.querySelector('i');
        if (themeIcon) {
            themeIcon.classList.remove('fa-moon');
            themeIcon.classList.add('fa-sun');
        }
    }
}

// ==================== FORMATTING UTILITIES ====================
window.formatDate = function(dateString) {
    const d = new Date(dateString);
    return d.toLocaleDateString('en-US', {
        weekday: 'short', year: 'numeric', month: 'short', day: 'numeric',
        hour: '2-digit', minute: '2-digit'
    });
};