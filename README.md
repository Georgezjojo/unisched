# University of Embu - AI-Powered Timetable Scheduling System

## Project Name: UniSched AI

A comprehensive AI-powered automated timetable scheduling and notification system for optimized university class management at the University of Embu.

## GitHub Deployment

This repository is ready to be hosted on GitHub. Once pushed, you can import the backend into Railway and the frontend into Vercel.

### GitHub Push Steps

1. Open a terminal at the repository root:
   ```powershell
   cd c:\Users\Georgez\Desktop\university-timetable
   ```
2. Initialize git (if not already initialized):
   ```powershell
   git init
   git add .
   git commit -m "Initial commit"
   git branch -M main
   ```
3. Add your GitHub remote and push:
   ```powershell
   git remote add origin https://github.com/<your-username>/university-timetable.git
   git push -u origin main
   ```

### Railway Backend

- Import the repo into Railway
- Set the root path to `backend`
- Use `backend/Procfile` or a Railway build command for Django
- Add environment variables for MySQL, SECRET_KEY, DEBUG, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, and FRONTEND_URL

### Vercel Frontend

- Import the repo into Vercel
- Set the project root to the `frontend` folder
- Vercel will use `frontend/vercel.json` to deploy the static frontend pages

## 🏗️ Project Structure
