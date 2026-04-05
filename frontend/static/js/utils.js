// frontend/static/js/utils.js
// Centralised utility functions for the whole application

// ==================== HTML ESCAPE ====================
if (typeof window.escapeHtml !== 'function') {
    window.escapeHtml = function(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    };
}

// ==================== DATE FORMATTING ====================
if (typeof window.formatDate !== 'function') {
    window.formatDate = function(dateString) {
        const d = new Date(dateString);
        return d.toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
    };
}

if (typeof window.formatTimeAgo !== 'function') {
    window.formatTimeAgo = function(timestamp) {
        const date = new Date(timestamp);
        const now = new Date();
        const diff = now - date;
        if (diff < 60000) return 'Just now';
        if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
        if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`;
        return date.toLocaleDateString();
    };
}

// ==================== TOAST NOTIFICATION ====================
if (typeof window.showToast !== 'function') {
    window.showToast = function(message, type = 'info') {
        const container = document.getElementById('toastContainer');
        if (container) {
            const toast = document.createElement('div');
            toast.className = `toast toast-${type}`;
            toast.innerHTML = `
                <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'danger' ? 'exclamation-circle' : 'info-circle'} me-2"></i>
                <span>${window.escapeHtml(message)}</span>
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

// ==================== SAFE AUTHENTICATED FETCH ====================
if (typeof window.safeFetch !== 'function') {
    window.safeFetch = async function(url, options = {}) {
        if (typeof authManager !== 'undefined' && authManager.authenticatedFetch) {
            return authManager.authenticatedFetch(url, options);
        }
        const token = localStorage.getItem('access_token');
        const headers = {
            'Content-Type': 'application/json',
            ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
            ...options.headers
        };
        const response = await fetch(url, { ...options, headers });
        if (!response.ok && response.status === 401) {
            // Attempt to redirect to login (or call authManager logout)
            if (typeof authManager !== 'undefined' && authManager.logout) {
                authManager.logout(true);
            } else {
                window.location.href = '/login/';
            }
            throw new Error('Unauthorized');
        }
        return response;
    };
}

// ==================== CURRENT WEEK CALCULATION ====================
if (typeof window.getCurrentWeekNumber !== 'function') {
    window.getCurrentWeekNumber = function(semesterStartDate) {
        // semesterStartDate should be a Date object (e.g., new Date(2025, 0, 13) for Jan 13, 2025)
        // If not provided, fallback to a default (adjust as needed)
        const start = semesterStartDate || new Date(new Date().getFullYear(), 0, 13); // Jan 13
        const now = new Date();
        if (now < start) {
            start.setFullYear(start.getFullYear() - 1);
        }
        const diffDays = Math.floor((now - start) / (1000 * 60 * 60 * 24));
        let week = Math.floor(diffDays / 7) + 1;
        return Math.min(14, Math.max(1, week));
    };
}