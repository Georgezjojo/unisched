# University Timetable System - API Documentation

## Overview
The University Timetable System provides a comprehensive RESTful API for managing academic scheduling, user management, and notifications.

**Base URL:** `https://api.timetable.university.edu/api/v1/`  
**API Version:** v1.0

## Authentication
All API endpoints require authentication using JWT tokens.

### Authentication Flow:
1. Login to obtain access and refresh tokens.
2. Include access token in Authorization header.
3. Refresh token when access token expires.

### Headers:
```http
Authorization: Bearer <access_token>
Content-Type: application/json