// ============================================
// Notification System – Full Manager
// Works with base template's IDs:
//   #notificationBell, #notificationDropdown, #notificationList,
//   #markAllRead, #notificationCount, #notificationBadge
// ============================================

// Toast fallback (in case window.showToast is not defined)
if (typeof window.showToast !== 'function') {
    window.showToast = (message, type = 'info') => {
        const container = document.getElementById('toastContainer');
        if (container) {
            const toast = document.createElement('div');
            toast.className = `toast toast-${type}`;
            toast.innerHTML = `
                <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'danger' ? 'exclamation-circle' : 'info-circle'} me-2"></i>
                <span>${message}</span>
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

class NotificationManager {
    constructor() {
        this.notifications = [];
        this.unreadCount = 0;
        this.pollingInterval = null;
        this._pollingFailures = 0;
        this._isPollingActive = false;
        this.POLLING_INTERVAL = 60000; // 60 seconds

        // DOM elements from base template
        this.notificationBell = document.getElementById('notificationBell');
        this.notificationDropdown = document.getElementById('notificationDropdown');
        this.notificationList = document.getElementById('notificationList');
        this.markAllReadBtn = document.getElementById('markAllRead');
        this.clearAllBtn = document.getElementById('clearAllBtn'); // optional
        this.notificationCountBadge = document.getElementById('notificationCount');
        this.sidebarBadge = document.getElementById('notificationBadge');
    }

    // Initialize notification system
    initialize() {
        if (!this.notificationBell || !this.notificationDropdown) {
            console.warn('Notification elements not found – skipping initialization.');
            return;
        }
        this.loadNotifications();
        this.startPolling();
        this.setupEventListeners();
        this.setupVisibilityListener();
    }

    // Load notifications from API
    async loadNotifications() {
        try {
            if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) return;

            // Fetch notifications (paginated list)
            const response = await authManager.authenticatedFetch('/api/notifications/?page=1&page_size=20');
            if (!response || !response.ok) throw new Error('Failed to load notifications');

            const data = await response.json();
            this.notifications = data.results || [];

            // Fetch unread count separately
            const countRes = await authManager.authenticatedFetch('/api/notifications/unread-count/');
            if (countRes && countRes.ok) {
                const countData = await countRes.json();
                this.unreadCount = countData.count || 0;
            } else {
                this.unreadCount = this.notifications.filter(n => !n.read).length;
            }

            this.renderNotificationList();
            this.updateBadges();
        } catch (error) {
            console.error('Error loading notifications:', error);
            this._pollingFailures++;
            if (this._pollingFailures > 2) {
                this.stopPolling();
            }
        }
    }

    // Start polling for new notifications
    startPolling() {
        if (this.pollingInterval) clearInterval(this.pollingInterval);
        this._isPollingActive = true;
        this.pollingInterval = setInterval(() => this.checkForNewNotifications(), this.POLLING_INTERVAL);
    }

    // Stop polling
    stopPolling() {
        if (this.pollingInterval) {
            clearInterval(this.pollingInterval);
            this.pollingInterval = null;
            this._isPollingActive = false;
        }
    }

    // Pause/resume polling based on page visibility
    setupVisibilityListener() {
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) {
                this.stopPolling();
            } else {
                if (typeof authManager !== 'undefined' && authManager.isAuthenticated() && !this._isPollingActive) {
                    this.startPolling();
                    this.checkForNewNotifications();
                }
            }
        });
    }

    // Check for new notifications (polling)
    async checkForNewNotifications() {
        if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
            this.stopPolling();
            return;
        }

        try {
            const response = await authManager.authenticatedFetch('/api/notifications/check-new/');
            if (!response) return;
            if (response.status === 404) {
                console.log('Notification check endpoint not available – stopping polling.');
                this.stopPolling();
                return;
            }
            if (!response.ok) throw new Error('Failed to check notifications');

            const data = await response.json();
            if (data.has_new) {
                this.loadNotifications();
                if (!window.location.pathname.includes('notifications')) {
                    this.showNewNotificationToast();
                }
            }
            this._pollingFailures = 0;
        } catch (error) {
            console.error('Error checking notifications:', error);
            this._pollingFailures++;
            if (this._pollingFailures > 2) {
                this.stopPolling();
            }
        }
    }

    // Render the dropdown notification list
    renderNotificationList() {
        if (!this.notificationList) return;

        if (this.notifications.length === 0) {
            this.notificationList.innerHTML = `
                <div class="notification-empty">
                    <i class="fas fa-bell-slash"></i>
                    <p>No new notifications</p>
                </div>
            `;
            return;
        }

        // Show only the 5 most recent notifications
        const recent = this.notifications.slice(0, 5);
        this.notificationList.innerHTML = recent.map(n => this.createDropdownItem(n)).join('');

        // Attach click handlers
        this.notificationList.querySelectorAll('.notification-item').forEach(item => {
            item.addEventListener('click', (e) => {
                const id = item.dataset.id;
                const notification = this.notifications.find(n => n.notification_id == id);
                if (notification) this.handleNotificationClick(notification);
            });
        });
    }

    // Create a single dropdown notification item (HTML string)
    createDropdownItem(notification) {
        const icon = this.getNotificationIcon(notification.notification_type);
        const title = this.escapeHtml(notification.title);
        const message = this.escapeHtml(notification.message.substring(0, 60)) + (notification.message.length > 60 ? '…' : '');
        const time = this.formatRelativeTime(notification.created_at);
        const unreadClass = notification.read ? '' : 'unread';
        return `
            <div class="notification-item ${unreadClass}" data-id="${notification.notification_id}">
                <div class="notification-icon">${icon}</div>
                <div class="notification-content">
                    <div class="notification-title">${title}</div>
                    <div class="notification-message">${message}</div>
                    <div class="notification-time">${time}</div>
                </div>
            </div>
        `;
    }

    // Update both badges
    updateBadges() {
        const displayCount = this.unreadCount > 9 ? '9+' : this.unreadCount;
        if (this.sidebarBadge) {
            this.sidebarBadge.textContent = displayCount;
            this.sidebarBadge.style.display = this.unreadCount ? 'inline-block' : 'none';
        }
        if (this.notificationCountBadge) {
            this.notificationCountBadge.textContent = displayCount;
            this.notificationCountBadge.style.display = this.unreadCount ? 'inline-block' : 'none';
        }

        // Dispatch custom event for lightweight notifications.js
        const event = new CustomEvent('notificationBadgeUpdate', { detail: { count: this.unreadCount } });
        document.dispatchEvent(event);
    }

    // Mark a single notification as read
    async markAsRead(notificationId) {
        try {
            if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) return;
            const response = await authManager.authenticatedFetch(`/api/notifications/${notificationId}/mark-read/`, { method: 'POST' });
            if (response && response.ok) {
                const notif = this.notifications.find(n => n.notification_id == notificationId);
                if (notif && !notif.read) {
                    notif.read = true;
                    this.unreadCount = Math.max(0, this.unreadCount - 1);
                    this.updateBadges();
                    this.renderNotificationList(); // refresh dropdown
                }
            } else if (response && response.status === 404) {
                window.showToast('Mark as read feature not available', 'info');
            }
        } catch (error) {
            console.error('Error marking notification as read:', error);
        }
    }

    // Mark all as read
    async markAllAsRead() {
        try {
            if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) return;
            const response = await authManager.authenticatedFetch('/api/notifications/mark-read/', { method: 'POST' });
            if (response && response.ok) {
                this.notifications.forEach(n => n.read = true);
                this.unreadCount = 0;
                this.updateBadges();
                this.renderNotificationList();
                window.showToast('All notifications marked as read', 'success');
            } else if (response && response.status === 404) {
                window.showToast('Mark all as read feature not available', 'info');
            }
        } catch (error) {
            console.error('Error marking all as read:', error);
        }
    }

    // Clear all notifications
    async clearAllNotifications() {
        if (!confirm('Clear all notifications? This cannot be undone.')) return;
        try {
            if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) return;
            const response = await authManager.authenticatedFetch('/api/notifications/clear-all/', { method: 'POST' });
            if (response && response.ok) {
                this.notifications = [];
                this.unreadCount = 0;
                this.updateBadges();
                this.renderNotificationList();
                window.showToast('All notifications cleared', 'success');
            } else if (response && response.status === 404) {
                window.showToast('Clear all feature not available', 'info');
            }
        } catch (error) {
            console.error('Error clearing notifications:', error);
        }
    }

    // Handle click on a notification (from dropdown)
    handleNotificationClick(notification) {
        if (!notification.read) this.markAsRead(notification.notification_id);
        if (notification.data && notification.data.action_url) {
            window.location.href = notification.data.action_url;
        } else {
            // Navigate to notifications page
            window.location.href = '/notifications/';
        }
    }

    // Show a toast when a new notification arrives
    showNewNotificationToast() {
        if (this.notifications.length > 0) {
            const latest = this.notifications[0];
            window.showToast(`New: ${latest.title}`, 'info');
        }
    }

    // Setup event listeners for buttons
    setupEventListeners() {
        if (this.markAllReadBtn) {
            this.markAllReadBtn.addEventListener('click', (e) => {
                e.preventDefault();
                this.markAllAsRead();
            });
        }
        if (this.clearAllBtn) {
            this.clearAllBtn.addEventListener('click', (e) => {
                e.preventDefault();
                this.clearAllNotifications();
            });
        }
    }

    // Clean up
    destroy() {
        this.stopPolling();
    }

    // ==================== UTILITY METHODS ====================

    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    getNotificationIcon(type) {
        const icons = {
            'class_reminder': '⏰',
            'venue_change': '📍',
            'timetable_update': '📅',
            'system_alert': '⚠️',
            'morning_reminder': '☀️',
            'venue_conflict': '⚠️',
            'message': '✉️',
            'success': '✅',
            'warning': '⚠️',
            'error': '❌'
        };
        return icons[type] || '🔔';
    }

    formatRelativeTime(timestamp) {
        const date = new Date(timestamp);
        const now = new Date();
        const diff = now - date;
        if (diff < 60000) return 'Just now';
        if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
        if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`;
        if (diff < 604800000) return `${Math.floor(diff / 86400000)}d ago`;
        return date.toLocaleDateString();
    }

    // ==================== NOTIFICATIONS PAGE METHODS ====================
    async renderNotificationsPage() {
        const container = document.getElementById('notificationsContainer');
        if (!container) return;

        container.innerHTML = '';

        if (this.notifications.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">🔔</div>
                    <h3>No notifications yet</h3>
                    <p>You'll see important updates here</p>
                </div>
            `;
            return;
        }

        // Group by date
        const grouped = {};
        this.notifications.forEach(n => {
            const date = new Date(n.created_at).toDateString();
            if (!grouped[date]) grouped[date] = [];
            grouped[date].push(n);
        });

        const sortedDates = Object.keys(grouped).sort((a, b) => new Date(b) - new Date(a));

        for (const date of sortedDates) {
            const header = document.createElement('div');
            header.className = 'notification-date-header';
            header.textContent = this.formatDateHeader(date);
            container.appendChild(header);

            grouped[date].forEach(n => {
                const el = this.createFullNotificationElement(n);
                container.appendChild(el);
            });
        }
    }

    createFullNotificationElement(notification) {
        const element = document.createElement('div');
        element.className = `notification-item ${notification.read ? '' : 'unread'}`;
        element.dataset.id = notification.notification_id;
        element.innerHTML = `
            <div class="notification-icon">${this.getNotificationIcon(notification.notification_type)}</div>
            <div class="notification-content">
                <div class="notification-header">
                    <div class="notification-title">${this.escapeHtml(notification.title)}</div>
                    <div class="notification-time">${this.formatAbsoluteTime(notification.created_at)}</div>
                </div>
                <div class="notification-message">${this.escapeHtml(notification.message)}</div>
                <div class="notification-actions">
                    <button class="btn btn-sm ${notification.read ? 'btn-secondary' : 'btn-primary'} mark-read-btn">
                        ${notification.read ? 'Mark as unread' : 'Mark as read'}
                    </button>
                </div>
            </div>
        `;

        const markBtn = element.querySelector('.mark-read-btn');
        if (markBtn) {
            markBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                if (notification.read) {
                    this.markAsUnread(notification.notification_id);
                } else {
                    this.markAsRead(notification.notification_id);
                }
            });
        }

        element.addEventListener('click', (e) => {
            if (!e.target.closest('.notification-actions')) {
                this.handleNotificationClick(notification);
            }
        });

        return element;
    }

    // Optional: if mark‑as‑unread is not implemented, this will show a toast.
    async markAsUnread(notificationId) {
        window.showToast('Mark as unread not yet implemented', 'info');
        // If the endpoint existed, it would be called here.
    }

    formatAbsoluteTime(timestamp) {
        const d = new Date(timestamp);
        return d.toLocaleString('en-US', {
            weekday: 'short', year: 'numeric', month: 'short', day: 'numeric',
            hour: '2-digit', minute: '2-digit'
        });
    }

    formatDateHeader(dateString) {
        const date = new Date(dateString);
        const today = new Date();
        const yesterday = new Date(today);
        yesterday.setDate(yesterday.getDate() - 1);

        if (date.toDateString() === today.toDateString()) return 'Today';
        if (date.toDateString() === yesterday.toDateString()) return 'Yesterday';
        return date.toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
    }
}

// ============================================
// Initialization
// ============================================
let notificationManager = null;

document.addEventListener('DOMContentLoaded', () => {
    if (typeof authManager !== 'undefined' && authManager.isAuthenticated && authManager.isAuthenticated()) {
        notificationManager = new NotificationManager();
        notificationManager.initialize();
    } else {
        const checkAuth = setInterval(() => {
            if (typeof authManager !== 'undefined' && authManager.isAuthenticated && authManager.isAuthenticated()) {
                clearInterval(checkAuth);
                notificationManager = new NotificationManager();
                notificationManager.initialize();
            }
        }, 100);
        setTimeout(() => clearInterval(checkAuth), 5000);
    }
});

// Stop polling on logout
document.addEventListener('auth:logout', () => {
    if (notificationManager) {
        notificationManager.stopPolling();
        notificationManager = null;
    }
});

// ============================================
// WebSocket (commented out – enable when backend is ready)
// ============================================
/*
function setupNotificationWebSocket() {
    if (!window.WebSocket || typeof authManager === 'undefined' || !authManager.isAuthenticated()) return;

    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProtocol}//${window.location.host}/ws/notifications/`;

    try {
        const socket = new WebSocket(wsUrl);
        socket.onopen = () => console.log('WebSocket connected');
        socket.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                if (data.type === 'new_notification' && notificationManager) {
                    notificationManager.loadNotifications();
                    notificationManager.showNewNotificationToast();
                }
            } catch (e) { console.error('WS parse error', e); }
        };
        socket.onclose = () => setTimeout(setupNotificationWebSocket, 5000);
        socket.onerror = (e) => console.error('WS error', e);
    } catch (e) { console.error('WS setup failed', e); }
}

if (window.WebSocket) {
    document.addEventListener('DOMContentLoaded', () => setTimeout(setupNotificationWebSocket, 1000));
}
*/

// Export for module environments
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { NotificationManager };
}