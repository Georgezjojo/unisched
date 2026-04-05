// ============================================
// Authentication and Authorization Module
// ============================================

class AuthManager {
    constructor() {
        this.token = localStorage.getItem('access_token');
        this.refreshToken = localStorage.getItem('refresh_token');
        this.user = this.loadUserFromStorage();
        this.refreshPromise = null; // prevent multiple refresh calls
    }

    // Load user object from localStorage
    loadUserFromStorage() {
        try {
            const userStr = localStorage.getItem('user');
            return userStr ? JSON.parse(userStr) : null;
        } catch (e) {
            console.error('Failed to parse user from storage', e);
            return null;
        }
    }

    // Save user object to localStorage
    saveUserToStorage(user) {
        this.user = user;
        if (user) {
            localStorage.setItem('user', JSON.stringify(user));
            // Also store individual fields for quick access
            localStorage.setItem('user_role', user.role || '');
            localStorage.setItem('user_id', user.id || '');
            localStorage.setItem('user_name', user.name || `${user.first_name || ''} ${user.last_name || ''}`.trim());
            localStorage.setItem('user_email', user.email || '');
        } else {
            localStorage.removeItem('user');
            localStorage.removeItem('user_role');
            localStorage.removeItem('user_id');
            localStorage.removeItem('user_name');
            localStorage.removeItem('user_email');
        }
    }

    // Check if user is authenticated
    isAuthenticated() {
        return !!this.token;
    }

    // Check if user has a specific role
    hasRole(role) {
        return this.user?.role === role;
    }

    // Check if user has any of the specified roles
    hasAnyRole(roles) {
        return roles.includes(this.user?.role);
    }

    // Get current user (returns a copy)
    getCurrentUser() {
        return this.user ? { ...this.user } : null;
    }

    // Login user
    async login(email, password) {
        try {
            const response = await fetch('/api/auth/login/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password }),
                credentials: 'include'
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Login failed');
            }

            // Store tokens
            this.token = data.access;
            this.refreshToken = data.refresh;
            localStorage.setItem('access_token', data.access);
            localStorage.setItem('refresh_token', data.refresh);

            // Store basic user info from login response
            if (data.user) {
                this.saveUserToStorage(data.user);
            }

            return { success: true };
        } catch (error) {
            console.error('Login error:', error);
            return { success: false, error: error.message };
        }
    }

    // Fetch user profile from API and update storage
    async loadUserProfile() {
        if (!this.token) return null;
        try {
            const response = await this.authenticatedFetch('/api/users/profile/');
            if (!response.ok) {
                console.error('Failed to load profile, status:', response.status);
                return null;
            }
            const userData = await response.json();
            this.saveUserToStorage(userData);
            return userData;
        } catch (error) {
            console.error('Load profile error:', error);
            return null;
        }
    }

    // Register new user (kept for potential use)
    async register(userData) {
        try {
            const response = await fetch('/api/auth/register/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(userData),
                credentials: 'include'
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Registration failed');
            }

            return { success: true, data };
        } catch (error) {
            console.error('Registration error:', error);
            return { success: false, error: error.message };
        }
    }

    // Refresh access token (with debouncing)
    async refreshAccessToken() {
        if (!this.refreshToken) return false;
        if (this.refreshPromise) return this.refreshPromise;

        this.refreshPromise = (async () => {
            try {
                const response = await fetch('/api/auth/refresh/', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ refresh: this.refreshToken }),
                    credentials: 'include'
                });

                if (!response.ok) throw new Error('Token refresh failed');

                const data = await response.json();
                this.token = data.access;
                localStorage.setItem('access_token', data.access);
                return true;
            } catch (error) {
                console.error('Token refresh error:', error);
                this.logout(false); // Clear tokens but don't redirect yet
                return false;
            } finally {
                this.refreshPromise = null;
            }
        })();

        return this.refreshPromise;
    }

    // Logout user – clear server session and local storage, then dispatch event
    async logout(redirect = true) {
        // Attempt to call backend logout endpoint with access token
        if (this.token) {
            try {
                await fetch('/api/auth/logout/', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${this.token}`
                    },
                    body: JSON.stringify({ refresh: this.refreshToken }),
                    credentials: 'include'
                });
            } catch (error) {
                console.error('Logout API call failed:', error);
            }
        }

        // Clear local storage
        this.token = null;
        this.refreshToken = null;
        this.user = null;

        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user');
        localStorage.removeItem('user_role');
        localStorage.removeItem('user_id');
        localStorage.removeItem('user_name');
        localStorage.removeItem('user_email');
        localStorage.removeItem('remember_me');

        // Dispatch event for other parts of the app to react
        document.dispatchEvent(new CustomEvent('auth:logout'));

        if (redirect) {
            window.location.href = '/login/';
        }
    }

    // Get authorization headers for API calls
    getAuthHeaders(additional = {}) {
        const headers = {
            'Content-Type': 'application/json',
            ...additional
        };
        if (this.token) {
            headers['Authorization'] = `Bearer ${this.token}`;
        }
        return headers;
    }

    // Make authenticated API call with auto token refresh
    async authenticatedFetch(url, options = {}) {
        // First attempt
        let response = await fetch(url, {
            ...options,
            headers: this.getAuthHeaders(options.headers),
            credentials: 'include'
        });

        // If token expired, try refresh once
        if (response.status === 401) {
            const refreshed = await this.refreshAccessToken();
            if (refreshed) {
                // Retry with new token
                response = await fetch(url, {
                    ...options,
                    headers: this.getAuthHeaders(options.headers),
                    credentials: 'include'
                });
            } else {
                throw new Error('Authentication failed');
            }
        }

        return response;
    }

    // Update user data after profile edit
    async updateUser(updatedData) {
        if (!this.token) return false;
        try {
            const response = await this.authenticatedFetch('/api/users/profile/', {
                method: 'PATCH',
                body: JSON.stringify(updatedData)
            });

            if (response.ok) {
                const userData = await response.json();
                this.saveUserToStorage(userData);
                return true;
            }
            return false;
        } catch (error) {
            console.error('Update user error:', error);
            return false;
        }
    }
}

// Initialize global instance
const authManager = new AuthManager();

// ============================================
// Route Guards
// ============================================

function requireAuth(allowedRoles = []) {
    if (!authManager.isAuthenticated()) {
        window.location.href = '/login/';
        return false;
    }
    if (allowedRoles.length > 0 && !authManager.hasAnyRole(allowedRoles)) {
        window.location.href = '/403/';
        return false;
    }
    return true;
}

function redirectIfAuthenticated() {
    if (authManager.isAuthenticated()) {
        window.location.href = '/dashboard/';
        return true;
    }
    return false;
}

// ============================================
// Toast helper (uses base template's showToast if available)
// ============================================
function safeShowToast(message, type = 'info') {
    if (typeof window.showToast === 'function') {
        window.showToast(message, type);
    } else {
        console.log(`Toast [${type}]: ${message}`);
        alert(message);
    }
}

// ============================================
// Form Handlers (automatically attach if forms exist)
// ============================================
document.addEventListener('DOMContentLoaded', () => {
    // Login form – ensure we don't attach multiple listeners
    const loginForm = document.getElementById('loginForm');
    if (loginForm && !loginForm.hasAttribute('data-listener-attached')) {
        loginForm.setAttribute('data-listener-attached', 'true');
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const email = document.getElementById('email')?.value;
            const password = document.getElementById('password')?.value;
            const rememberMe = document.getElementById('remember')?.checked || false;

            if (!email || !password) {
                safeShowToast('Please enter both email and password', 'danger');
                return;
            }

            const submitBtn = loginForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.textContent;
            submitBtn.disabled = true;
            submitBtn.textContent = 'Logging in...';

            const result = await authManager.login(email, password);

            if (result.success) {
                if (rememberMe) {
                    localStorage.setItem('remember_me', 'true');
                } else {
                    localStorage.removeItem('remember_me');
                }
                safeShowToast('Login successful!', 'success');
                // Redirect immediately – profile will load on dashboard page
                window.location.href = '/dashboard/';
            } else {
                safeShowToast(result.error || 'Invalid email or password', 'danger');
                submitBtn.disabled = false;
                submitBtn.textContent = originalText;
            }
        });
    }

    // Forgot password form
    const forgotPasswordForm = document.getElementById('forgotPasswordForm');
    if (forgotPasswordForm && !forgotPasswordForm.hasAttribute('data-listener-attached')) {
        forgotPasswordForm.setAttribute('data-listener-attached', 'true');
        forgotPasswordForm.addEventListener('submit', async (e) => {
            e.preventDefault();

            const email = document.getElementById('email')?.value;
            if (!email) {
                safeShowToast('Please enter your email address', 'danger');
                return;
            }

            const submitBtn = forgotPasswordForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.textContent;
            submitBtn.disabled = true;
            submitBtn.textContent = 'Sending...';

            try {
                const response = await fetch('/api/auth/password-reset/', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ email }),
                    credentials: 'include'
                });

                if (response.ok) {
                    safeShowToast('Password reset link sent to your email', 'success');
                    forgotPasswordForm.reset();
                } else {
                    const data = await response.json();
                    safeShowToast(data.error || 'Error sending reset link', 'danger');
                }
            } catch (error) {
                safeShowToast('Network error', 'danger');
            } finally {
                submitBtn.disabled = false;
                submitBtn.textContent = originalText;
            }
        });
    }

    // Redirect if already authenticated (on public auth pages)
    if (window.location.pathname.includes('/login') ||
        window.location.pathname.includes('/register') ||
        window.location.pathname.includes('/password-reset')) {
        redirectIfAuthenticated();
    }
});

// ============================================
// Expose authManager globally
// ============================================
window.authManager = authManager;