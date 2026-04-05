// ============================================
// Notifications Helper – updates unread badge
// ============================================

(function() {
    console.log('Notifications.js loaded (lightweight badge updater)');

    // Toast fallback (same as in main.js, for consistency)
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

    // Private variables (no global pollution)
    let pollingInterval = null;
    let isPollingActive = false;
    const POLLING_INTERVAL = 60000; // 60 seconds

    /**
     * Fetch unread notification count and update both badges
     */
    async function fetchUnreadCount() {
        // If the full notification manager exists, use its count to avoid extra API calls
        if (typeof window.notificationManager !== 'undefined' && window.notificationManager) {
            updateNotificationBadges(window.notificationManager.unreadCount);
            return;
        }

        // Otherwise fetch manually
        if (typeof authManager === 'undefined' || !authManager.isAuthenticated()) {
            return;
        }

        try {
            const response = await authManager.authenticatedFetch('/api/notifications/unread-count/');
            if (response && response.ok) {
                const data = await response.json();
                const count = data.count || 0;
                updateNotificationBadges(count);
            } else {
                console.warn('Failed to fetch unread count, status:', response?.status);
            }
        } catch (error) {
            // Silently ignore – user may not be authenticated
            console.log('Notification service unavailable or user not authenticated');
        }
    }

    /**
     * Update both notification badges (sidebar and top bar)
     * @param {number} count - unread count
     */
    function updateNotificationBadges(count) {
        // Sidebar badge (inside the notifications link)
        const sidebarBadge = document.getElementById('notificationBadge');
        if (sidebarBadge) {
            sidebarBadge.textContent = count > 9 ? '9+' : count;
            sidebarBadge.style.display = count ? 'inline-block' : 'none';
        }

        // Top bar notification bell badge
        const topBarBadge = document.getElementById('notificationCount');
        if (topBarBadge) {
            topBarBadge.textContent = count > 9 ? '9+' : count;
            topBarBadge.style.display = count ? 'inline-block' : 'none';
        }
    }

    /**
     * Start polling (if not already started and full manager not present)
     */
    function startPolling() {
        if (pollingInterval || isPollingActive) return;
        if (window.notificationManager) return; // full manager active, do nothing

        isPollingActive = true;
        pollingInterval = setInterval(fetchUnreadCount, POLLING_INTERVAL);
    }

    /**
     * Stop polling
     */
    function stopPolling() {
        if (pollingInterval) {
            clearInterval(pollingInterval);
            pollingInterval = null;
        }
        isPollingActive = false;
    }

    /**
     * Set up visibility change listener to pause polling when tab is hidden
     */
    function setupVisibilityListener() {
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) {
                // Tab hidden – stop polling
                stopPolling();
            } else {
                // Tab visible again – restart polling if needed and fetch immediately
                if (!window.notificationManager) {
                    startPolling();
                    fetchUnreadCount(); // immediate refresh
                }
            }
        });
    }

    // Expose necessary functions globally (if needed)
    window.updateNotificationBadges = updateNotificationBadges;
    window.fetchUnreadCount = fetchUnreadCount;

    // Run on page load if user is authenticated
    document.addEventListener('DOMContentLoaded', function() {
        const isAuthenticated = (typeof authManager !== 'undefined' && authManager.isAuthenticated?.()) ||
                                !!localStorage.getItem('access_token');

        if (isAuthenticated) {
            fetchUnreadCount();
            // Only start polling if the full notification manager is not active
            if (!window.notificationManager) {
                startPolling();
            }
            setupVisibilityListener();
        }
    });

    // Stop polling on logout (listen for custom event)
    document.addEventListener('auth:logout', () => {
        stopPolling();
    });

    // If the full notification manager updates the badge, we can update our display too
    document.addEventListener('notificationBadgeUpdate', (e) => {
        if (e.detail && typeof e.detail.count !== 'undefined') {
            updateNotificationBadges(e.detail.count);
        }
    });
})();