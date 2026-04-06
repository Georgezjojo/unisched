// ============================================
// Timetable Generation Manager (AI Wizard)
// Handles multi‑step form, API calls, and progress polling
// ============================================

class TimetableGenerator {
    constructor() {
        this.currentStep = 1;
        this.currentTaskId = null;
        this.pollingInterval = null;
        this.generatedTimetableId = null; // store the ID after success
    }

    // Main initialisation
    init() {
        this.setupEventListeners();
        this.updateStepIndicator();
        this.setDefaultDates();
        this.populateAcademicYears();
    }

    setDefaultDates() {
        const today = new Date();
        const nextMonday = new Date(today);
        nextMonday.setDate(today.getDate() + ((1 + 7 - today.getDay()) % 7));

        const startDate = document.getElementById('startDate');
        if (startDate) {
            startDate.value = nextMonday.toISOString().split('T')[0];
        }

        const endDate = document.getElementById('endDate');
        if (endDate) {
            const endDateObj = new Date(nextMonday);
            endDateObj.setDate(nextMonday.getDate() + 90);
            endDate.value = endDateObj.toISOString().split('T')[0];
        }
    }

    populateAcademicYears() {
        const yearSelect = document.getElementById('academicYear');
        if (!yearSelect) return;
        const currentYear = new Date().getFullYear();
        const startYear = 2025;
        const endYear = startYear + 5;
        yearSelect.innerHTML = '<option value="">Select Academic Year</option>';
        for (let y = startYear; y <= endYear; y++) {
            const option = document.createElement('option');
            option.value = y;
            option.textContent = `${y}/${y+1}`;
            yearSelect.appendChild(option);
        }
        if (currentYear >= startYear && currentYear <= endYear) {
            yearSelect.value = currentYear;
        } else {
            yearSelect.value = startYear;
        }
    }

    setupEventListeners() {
        // Scope change
        const scopeSelect = document.getElementById('generationScope');
        if (scopeSelect) {
            scopeSelect.addEventListener('change', (e) => this.handleScopeChange(e.target.value));
        }

        // Algorithm change
        const algorithmSelect = document.getElementById('algorithm');
        if (algorithmSelect) {
            algorithmSelect.addEventListener('change', (e) => this.updateAlgorithmParameters(e.target.value));
        }

        // Date validation
        const startDate = document.getElementById('startDate');
        const endDate = document.getElementById('endDate');
        if (startDate) startDate.addEventListener('change', () => this.validateDates());
        if (endDate) endDate.addEventListener('change', () => this.validateDates());

        // Generate from scratch toggle
        const generateScratch = document.getElementById('generateFromScratch');
        if (generateScratch) {
            generateScratch.addEventListener('change', (e) => this.toggleExistingTimetable(e.target.checked));
        }
    }

    toggleExistingTimetable(checked) {
        const considerExisting = document.getElementById('considerExisting');
        if (considerExisting) {
            considerExisting.disabled = checked;
            if (checked) considerExisting.checked = false;
        }
    }

    async handleScopeChange(scope) {
        const scopeSelection = document.getElementById('scopeSelection');
        const scopeLabel = document.getElementById('scopeLabel');
        const scopeValue = document.getElementById('scopeValue');

        if (!scopeSelection || !scopeLabel || !scopeValue) return;

        if (!scope) {
            scopeSelection.style.display = 'none';
            return;
        }

        scopeSelection.style.display = 'block';

        switch (scope) {
            case 'school':
                scopeLabel.textContent = 'Select School';
                await this.loadSchools(scopeValue);
                break;
            case 'department':
                scopeLabel.textContent = 'Select Department';
                await this.loadDepartments(scopeValue);
                break;
            case 'course':
                scopeLabel.textContent = 'Select Course';
                await this.loadCourses(scopeValue);
                break;
            default:
                scopeSelection.style.display = 'none';
        }
    }

    async loadSchools(selectElement) {
        selectElement.innerHTML = '<option value="">Loading schools...</option>';
        try {
            const response = await authManager.authenticatedFetch('/api/schools/');
            if (!response.ok) throw new Error('Failed to load schools');
            const data = await response.json();
            const schools = data.results || data;
            selectElement.innerHTML = '<option value="">Select School</option>';
            schools.forEach(school => {
                const opt = document.createElement('option');
                opt.value = school.id;
                opt.textContent = school.name;
                selectElement.appendChild(opt);
            });
        } catch (error) {
            console.error('Error loading schools:', error);
            selectElement.innerHTML = '<option value="">Error loading schools</option>';
        }
    }

    async loadDepartments(selectElement) {
        selectElement.innerHTML = '<option value="">Loading departments...</option>';
        try {
            const response = await authManager.authenticatedFetch('/api/departments/');
            if (!response.ok) throw new Error('Failed to load departments');
            const data = await response.json();
            const departments = data.results || data;
            selectElement.innerHTML = '<option value="">Select Department</option>';
            departments.forEach(dept => {
                const opt = document.createElement('option');
                opt.value = dept.id;
                opt.textContent = dept.name;
                selectElement.appendChild(opt);
            });
        } catch (error) {
            console.error('Error loading departments:', error);
            selectElement.innerHTML = '<option value="">Error loading departments</option>';
        }
    }

    async loadCourses(selectElement) {
        selectElement.innerHTML = '<option value="">Loading courses...</option>';
        try {
            const response = await authManager.authenticatedFetch('/api/courses/');
            if (!response.ok) throw new Error('Failed to load courses');
            const data = await response.json();
            const courses = data.results || data;
            selectElement.innerHTML = '<option value="">Select Course</option>';
            courses.forEach(course => {
                const opt = document.createElement('option');
                opt.value = course.id;
                opt.textContent = `${course.code} - ${course.name}`;
                selectElement.appendChild(opt);
            });
        } catch (error) {
            console.error('Error loading courses:', error);
            selectElement.innerHTML = '<option value="">Error loading courses</option>';
        }
    }

    updateAlgorithmParameters(algorithm) {
        const paramsSection = document.querySelector('.algorithm-parameters');
        if (paramsSection) {
            paramsSection.style.display = algorithm === 'manual' ? 'none' : 'block';
        }
        this.updatePreview(algorithm);
    }

    updatePreview(algorithm) {
        const previewScope = document.getElementById('previewScope');
        if (previewScope) previewScope.textContent = algorithm ? algorithm.charAt(0).toUpperCase() + algorithm.slice(1) : '-';
        this.loadPreviewCounts();
    }

    async loadPreviewCounts() {
        const scope = document.getElementById('generationScope')?.value;
        const scopeId = document.getElementById('scopeValue')?.value;
        if (!scope || !scopeId) return;

        let url = '';
        if (scope === 'school') {
            url = `/api/schools/${scopeId}/`;
        } else if (scope === 'department') {
            url = `/api/departments/${scopeId}/`;
        } else if (scope === 'course') {
            url = `/api/courses/${scopeId}/`;
        }
        if (!url) return;

        try {
            const response = await authManager.authenticatedFetch(url);
            if (response.ok) {
                const data = await response.json();
                const previewUnits = document.getElementById('previewUnits');
                const previewLecturers = document.getElementById('previewLecturers');
                const previewVenues = document.getElementById('previewVenues');

                if (previewUnits) previewUnits.textContent = data.units_count ?? '?';
                if (previewLecturers) previewLecturers.textContent = data.lecturers_count ?? '?';
                if (previewVenues) previewVenues.textContent = data.venues_count ?? '?';
            }
        } catch (error) {
            console.error('Error loading preview counts:', error);
        }

        const previewTime = document.getElementById('previewTime');
        if (previewTime) previewTime.textContent = '2-5 min';
    }

    validateDates() {
        const start = document.getElementById('startDate')?.value;
        const end = document.getElementById('endDate')?.value;
        if (start && end && new Date(start) > new Date(end)) {
            showToast('Start date must be before end date', 'danger');
            document.getElementById('endDate').value = '';
        }
    }

    nextStep(step) {
        if (!this.validateStep(this.currentStep)) return;

        document.getElementById(`step${this.currentStep}`)?.classList.remove('active');
        document.querySelector(`.step[data-step="${this.currentStep}"]`)?.classList.remove('active');

        document.getElementById(`step${step}`)?.classList.add('active');
        document.querySelector(`.step[data-step="${step}"]`)?.classList.add('active');

        this.currentStep = step;
        this.updateStepIndicator();

        if (step === 3) this.loadGenerationPreview();
    }

    previousStep(step) {
        document.getElementById(`step${this.currentStep}`)?.classList.remove('active');
        document.querySelector(`.step[data-step="${this.currentStep}"]`)?.classList.remove('active');

        document.getElementById(`step${step}`)?.classList.add('active');
        document.querySelector(`.step[data-step="${step}"]`)?.classList.add('active');

        this.currentStep = step;
        this.updateStepIndicator();
    }

    updateStepIndicator() {
        document.querySelectorAll('.step').forEach(step => {
            const num = parseInt(step.dataset.step);
            if (num < this.currentStep) {
                step.classList.add('completed');
                step.classList.remove('active');
            } else if (num === this.currentStep) {
                step.classList.add('active');
                step.classList.remove('completed');
            } else {
                step.classList.remove('active', 'completed');
            }
        });
    }

    validateStep(step) {
        switch (step) {
            case 1: return this.validateConfiguration();
            case 2: return this.validateConstraints();
            default: return true;
        }
    }

    validateConfiguration() {
        const scope = document.getElementById('generationScope')?.value;
        const year = document.getElementById('academicYear')?.value;
        const semester = document.getElementById('semester')?.value;
        const start = document.getElementById('startDate')?.value;
        const end = document.getElementById('endDate')?.value;
        const algo = document.getElementById('algorithm')?.value;
        const scopeVal = document.getElementById('scopeValue')?.value;

        if (!scope || !year || !semester || !start || !end || !algo) {
            showToast('Please fill all required fields', 'danger');
            return false;
        }

        if (!scopeVal) {
            showToast(`Please select a ${scope}`, 'danger');
            return false;
        }
        return true;
    }

    validateConstraints() {
        const cat1Start = document.getElementById('cat1Start')?.value;
        const cat1End = document.getElementById('cat1End')?.value;
        if (cat1Start && cat1End && new Date(cat1Start) > new Date(cat1End)) {
            showToast('CAT 1 start date must be before end date', 'danger');
            return false;
        }
        return true;
    }

    loadGenerationPreview() {
        const scope = document.getElementById('generationScope')?.value;
        const scopeVal = document.getElementById('scopeValue')?.value;
        const previewScope = document.getElementById('previewScope');
        if (previewScope) {
            previewScope.textContent = scope.charAt(0).toUpperCase() + scope.slice(1) +
                (scopeVal ? ` (#${scopeVal})` : '');
        }
        this.loadPreviewCounts();
    }

    collectGenerationData() {
        const scope = document.getElementById('generationScope')?.value;
        const scopeId = document.getElementById('scopeValue')?.value || null;

        const payload = {
            scope_type: scope,
            academic_year: parseInt(document.getElementById('academicYear')?.value),
            semester: parseInt(document.getElementById('semester')?.value),
            start_date: document.getElementById('startDate')?.value,
            end_date: document.getElementById('endDate')?.value,
            algorithm: document.getElementById('algorithm')?.value,
            consider_existing: document.getElementById('considerExisting')?.checked || false,
            generate_from_scratch: document.getElementById('generateFromScratch')?.checked || false,
            hard_constraints: {
                lecturer_availability: document.getElementById('lecturerAvailability')?.checked || false,
                unit_requirements: document.getElementById('unitRequirements')?.checked || false
            },
            soft_constraints: {
                workload_balance: document.getElementById('workloadBalance')?.value || 'moderate',
                time_preferences: document.getElementById('timePreferences')?.value || 'afternoon',
                venue_proximity: document.getElementById('venueProximity')?.value || 'normal',
                break_times: Array.from(document.querySelectorAll('input[name="breakTimes"]:checked')).map(cb => cb.value)
            },
            special: {
                cat_weeks: {
                    cat1: { start: document.getElementById('cat1Start')?.value, end: document.getElementById('cat1End')?.value },
                    cat2: { start: document.getElementById('cat2Start')?.value, end: document.getElementById('cat2End')?.value }
                },
                exam_weeks: {
                    start: document.getElementById('examStart')?.value,
                    end: document.getElementById('examEnd')?.value
                },
                avoid_exam_conflicts: document.getElementById('avoidExamConflicts')?.checked || false
            },
            algorithm_params: {
                population_size: parseInt(document.getElementById('populationSize')?.value) || 100,
                generations: parseInt(document.getElementById('generations')?.value) || 500,
                mutation_rate: (parseInt(document.getElementById('mutationRate')?.value) || 10) / 100,
                crossover_rate: (parseInt(document.getElementById('crossoverRate')?.value) || 80) / 100
            }
        };

        if (scope && scopeId) {
            // Set scope_id as required by backend
            payload.scope_id = parseInt(scopeId);
            // Also set the specific ID for backward compatibility (optional)
            if (scope === 'school') {
                payload.school_id = parseInt(scopeId);
            } else if (scope === 'department') {
                payload.department_id = parseInt(scopeId);
            } else if (scope === 'course') {
                payload.course_id = parseInt(scopeId);
            }
        } else if (scope === 'university') {
            payload.scope_id = null;
        }

        return payload;
    }

    async startGeneration() {
        if (!this.validateGenerationParams()) return;

        const data = this.collectGenerationData();

        const startBtn = document.getElementById('startGenerationBtn');
        if (!startBtn) return;
        startBtn.disabled = true;
        startBtn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Starting...';

        try {
            const response = await authManager.authenticatedFetch('/api/timetables/generate/', {
                method: 'POST',
                body: JSON.stringify(data)
            });
            const result = await response.json();

            if (!response.ok) {
                // Extract detailed error message
                let errorMsg = result.message || result.error || 'Generation failed';
                if (result.errors) {
                    errorMsg = JSON.stringify(result.errors);
                }
                throw new Error(errorMsg);
            }

            if (!result.success) {
                throw new Error(result.message || 'Generation failed');
            }

            this.currentTaskId = result.task_id;
            showToast('Timetable generation started', 'success');

            const progressSection = document.getElementById('progressSection');
            if (progressSection) progressSection.style.display = 'block';
            this.resetProgress();
            this.startPolling();

        } catch (error) {
            console.error('Generation error:', error);
            showToast(error.message || 'Failed to start generation', 'danger');
            startBtn.disabled = false;
            startBtn.innerHTML = '<i class="fas fa-bolt me-2"></i>Start Generation';
        }
    }

    validateGenerationParams() {
        const pop = parseInt(document.getElementById('populationSize')?.value);
        const gens = parseInt(document.getElementById('generations')?.value);
        const mut = parseInt(document.getElementById('mutationRate')?.value);
        const cross = parseInt(document.getElementById('crossoverRate')?.value);

        if (!pop || !gens || !mut || !cross) {
            showToast('Please fill all algorithm parameters', 'danger');
            return false;
        }
        if (pop < 50 || pop > 500) {
            showToast('Population size must be between 50 and 500', 'danger');
            return false;
        }
        if (gens < 100 || gens > 1000) {
            showToast('Generations must be between 100 and 1000', 'danger');
            return false;
        }
        return true;
    }

    resetProgress() {
        const bar = document.getElementById('generationProgress');
        const percentSpan = document.getElementById('progressPercent');
        const textSpan = document.getElementById('progressText');
        const details = document.getElementById('progressDetails');

        if (bar) bar.style.width = '0%';
        if (percentSpan) percentSpan.textContent = '0%';
        if (textSpan) textSpan.textContent = 'Queued...';
        if (details) details.innerHTML = '<div>Task queued...</div>';
    }

    startPolling() {
        if (this.pollingInterval) clearInterval(this.pollingInterval);
        this.pollingInterval = setInterval(() => this.checkStatus(), 2000);
    }

    async checkStatus() {
        if (!this.currentTaskId) return;

        try {
            const response = await authManager.authenticatedFetch(`/api/timetables/generate/status/${this.currentTaskId}/`);
            const data = await response.json();

            if (data.state === 'PENDING') {
                this.updateProgress(0, 'Queued...');
            } else if (data.state === 'PROGRESS') {
                const progress = data.progress || 0;
                const status = data.status || 'Processing...';
                this.updateProgress(progress, status);
                if (data.result && data.result.details) {
                    this.addProgressDetail(data.result.details);
                }
            } else if (data.state === 'SUCCESS') {
                clearInterval(this.pollingInterval);
                this.updateProgress(100, 'Complete!');
                this.addProgressDetail('Generation completed successfully!');

                const taskResult = data.result || {};
                if (taskResult.timetable_id) {
                    this.generatedTimetableId = taskResult.timetable_id;
                    await this.loadTimetablePreview(taskResult.timetable_id);
                    this.displayGenerationResults(taskResult);
                } else {
                    this.addProgressDetail('No timetable ID returned.');
                }

                this.nextStep(4);

                const startBtn = document.getElementById('startGenerationBtn');
                if (startBtn) {
                    startBtn.disabled = false;
                    startBtn.innerHTML = '<i class="fas fa-bolt me-2"></i>Start Generation';
                }
            } else if (data.state === 'FAILURE') {
                clearInterval(this.pollingInterval);
                this.updateProgress(0, 'Failed');
                this.addProgressDetail(`Error: ${data.status || data.error || 'Unknown error'}`);
                showToast('Timetable generation failed. Check logs.', 'danger');
                const startBtn = document.getElementById('startGenerationBtn');
                if (startBtn) {
                    startBtn.disabled = false;
                    startBtn.innerHTML = '<i class="fas fa-bolt me-2"></i>Start Generation';
                }
            }
        } catch (error) {
            console.error('Polling error:', error);
            clearInterval(this.pollingInterval);
            showToast('Error checking generation status', 'danger');
            const startBtn = document.getElementById('startGenerationBtn');
            if (startBtn) {
                startBtn.disabled = false;
                startBtn.innerHTML = '<i class="fas fa-bolt me-2"></i>Start Generation';
            }
        }
    }

    updateProgress(progress, message) {
        const bar = document.getElementById('generationProgress');
        const percentSpan = document.getElementById('progressPercent');
        const textSpan = document.getElementById('progressText');

        if (bar) bar.style.width = progress + '%';
        if (percentSpan) percentSpan.textContent = Math.floor(progress) + '%';
        if (textSpan) textSpan.textContent = message;
    }

    addProgressDetail(message) {
        const details = document.getElementById('progressDetails');
        if (!details) return;
        const time = new Date().toLocaleTimeString();
        details.innerHTML += `<div>[${time}] ${escapeHtml(message)}</div>`;
        details.scrollTop = details.scrollHeight;
    }

    async loadTimetablePreview(timetableId) {
        const container = document.getElementById('generatedTimetablePreview');
        if (!container) return;

        container.innerHTML = '<div class="text-center py-5"><div class="spinner-border text-primary" role="status"></div></div>';

        try {
            // Fetch slots for this timetable
            const slotsResponse = await authManager.authenticatedFetch(`/api/timetables/slots/?timetable_id=${timetableId}`);
            if (!slotsResponse.ok) throw new Error('Failed to fetch slots');
            const slotsData = await slotsResponse.json();
            let slots = slotsData.results || slotsData;

            if (!slots.length) {
                container.innerHTML = '<div class="empty-state">No slots found for this timetable.</div>';
                return;
            }

            // Helper to extract field safely
            const getSlotField = (slot, path) => {
                return path.split('.').reduce((obj, key) => obj && obj[key] !== undefined ? obj[key] : null, slot);
            };

            // Transform slots to have flat fields
            slots = slots.map(slot => ({
                slot_id: slot.slot_id,
                day: slot.day,
                time_slot: slot.time_slot,
                week_number: slot.week_number,
                unit_code: getSlotField(slot, 'unit.code') || slot.unit_code || '?',
                unit_name: getSlotField(slot, 'unit.name') || slot.unit_name || '',
                lecturer_name: getSlotField(slot, 'lecturer.user.full_name') || getSlotField(slot, 'lecturer.user.first_name') || slot.lecturer_name || 'Staff',
                venue_name: getSlotField(slot, 'venue.name') || slot.venue_name || 'TBA',
                topic: slot.topic || ''
            }));

            // Get unique time slots and sort them
            const timeSlots = [...new Set(slots.map(slot => slot.time_slot))].sort((a, b) => {
                const startA = parseInt(a.split('-')[0].split(':')[0]);
                const startB = parseInt(b.split('-')[0].split(':')[0]);
                return startA - startB;
            });

            // Days in order
            const daysOrder = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'];
            const dayDisplay = {
                monday: 'Monday',
                tuesday: 'Tuesday',
                wednesday: 'Wednesday',
                thursday: 'Thursday',
                friday: 'Friday'
            };

            // Build grid
            const grid = {};
            daysOrder.forEach(day => { grid[day] = {}; });
            slots.forEach(slot => {
                if (grid[slot.day]) {
                    grid[slot.day][slot.time_slot] = slot;
                }
            });

            let html = `
                <div class="table-responsive">
                    <table class="table table-bordered timetable-preview-table">
                        <thead>
                            <tr>
                                <th>Time</th>
                                ${daysOrder.map(day => `<th>${dayDisplay[day]}</th>`).join('')}
                            </tr>
                        </thead>
                        <tbody>
            `;

            for (const timeSlot of timeSlots) {
                html += `<tr><td class="time-slot-label">${escapeHtml(timeSlot)}</td>`;
                for (const day of daysOrder) {
                    const slot = grid[day][timeSlot];
                    if (slot) {
                        html += `
                            <td class="slot-cell" onclick="timetableGenerator?.showSlotDetails('${slot.slot_id}')">
                                <div class="slot-unit"><strong>${escapeHtml(slot.unit_code)}</strong><br>${escapeHtml(slot.unit_name)}</div>
                                <div class="slot-lecturer"><i class="fas fa-user"></i> ${escapeHtml(slot.lecturer_name)}</div>
                                <div class="slot-venue"><i class="fas fa-map-marker-alt"></i> ${escapeHtml(slot.venue_name)}</div>
                                ${slot.topic ? `<div class="slot-topic small text-muted">${escapeHtml(slot.topic)}</div>` : ''}
                            </td>
                        `;
                    } else {
                        html += `<td class="empty-slot">–</td>`;
                    }
                }
                html += `</tr>`;
            }

            html += `
                        </tbody>
                    </table>
                </div>
                <style>
                    .timetable-preview-table th, .timetable-preview-table td {
                        vertical-align: top;
                        padding: 0.75rem;
                    }
                    .time-slot-label {
                        font-weight: 600;
                        background-color: #f8f9fa;
                    }
                    .slot-cell {
                        background-color: #e9f7ef;
                        cursor: pointer;
                        transition: background 0.2s;
                    }
                    .slot-cell:hover {
                        background-color: #d4e6d9;
                    }
                    .empty-slot {
                        background-color: #fff;
                        color: #aaa;
                    }
                    .slot-unit {
                        margin-bottom: 4px;
                    }
                    .slot-lecturer, .slot-venue {
                        font-size: 0.85rem;
                        color: #555;
                    }
                </style>
            `;

            container.innerHTML = html;
        } catch (error) {
            console.error('Error loading timetable preview:', error);
            container.innerHTML = '<div class="alert alert-danger">Failed to load timetable preview.</div>';
        }
    }

    async showSlotDetails(slotId) {
        try {
            const response = await authManager.authenticatedFetch(`/api/timetable-slots/${slotId}/`);
            if (!response.ok) throw new Error('Failed to fetch slot details');
            const slot = await response.json();

            // Extract fields safely
            const unitCode = slot.unit?.code || slot.unit_code || 'N/A';
            const unitName = slot.unit?.name || slot.unit_name || '';
            const lecturerName = slot.lecturer?.user?.full_name || slot.lecturer_name || 'Staff';
            const venueName = slot.venue?.name || slot.venue_name || 'TBA';
            const day = slot.day ? slot.day.charAt(0).toUpperCase() + slot.day.slice(1) : 'Unknown';
            const timeSlot = slot.time_slot || 'TBA';
            const week = slot.week_number || '?';

            const modal = document.getElementById('classDetailsModal');
            if (!modal) {
                console.warn('Modal element not found');
                showToast('Class details: ' + unitCode, 'info');
                return;
            }

            const content = `
                <p><strong>Unit:</strong> ${escapeHtml(unitCode)} - ${escapeHtml(unitName)}</p>
                <p><strong>Lecturer:</strong> ${escapeHtml(lecturerName)}</p>
                <p><strong>Venue:</strong> ${escapeHtml(venueName)}</p>
                <p><strong>Day:</strong> ${escapeHtml(day)}</p>
                <p><strong>Time:</strong> ${escapeHtml(timeSlot)}</p>
                <p><strong>Week:</strong> ${escapeHtml(week)}</p>
            `;

            const modalContent = modal.querySelector('.modal-body');
            if (modalContent) modalContent.innerHTML = content;

            modal.style.display = 'block';
            document.body.style.overflow = 'hidden';

            // Attach add-to-calendar button handler if not already
            const addBtn = document.getElementById('addToCalendarBtn');
            if (addBtn && !addBtn._listenerAdded) {
                addBtn._listenerAdded = true;
                addBtn.addEventListener('click', () => {
                    const ics = `BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//UniSched AI//EN\nBEGIN:VEVENT\nSUMMARY:${unitCode} ${unitName}\nDTSTART:20260315T090000\nDTEND:20260315T110000\nDESCRIPTION:${unitCode} with ${lecturerName} at ${venueName}\nEND:VEVENT\nEND:VCALENDAR`;
                    const blob = new Blob([ics], { type: 'text/calendar' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = 'class.ics';
                    a.click();
                    URL.revokeObjectURL(url);
                    showToast('Calendar file downloaded', 'success');
                    closeModal('classDetailsModal');
                });
            }

        } catch (error) {
            console.error('Error fetching slot details:', error);
            showToast('Could not load class details', 'danger');
        }
    }

    displayGenerationResults(result) {
        const satisfiedElem = document.getElementById('satisfiedConstraints');
        const softElem = document.getElementById('softConstraints');
        const fitnessElem = document.getElementById('fitnessScore');
        const timeElem = document.getElementById('generationTime');
        const conflictList = document.getElementById('conflictList');

        if (satisfiedElem) satisfiedElem.textContent = result.total_slots ?? '?';
        if (softElem) softElem.textContent = result.conflicts_resolved ?? '0';
        if (fitnessElem) fitnessElem.textContent = result.fitness_score ? result.fitness_score.toFixed(2) : '?';
        if (timeElem) timeElem.textContent = 'N/A';

        if (conflictList) {
            if (result.conflicts_resolved > 0) {
                conflictList.innerHTML = `<div class="alert alert-warning">${result.conflicts_resolved} conflicts were resolved during generation.</div>`;
            } else {
                conflictList.innerHTML = '<div class="empty-state text-center py-4"><div class="empty-icon fs-1">✅</div><p class="text-muted">No conflicts detected</p></div>';
            }
        }
    }

    regenerateTimetable() {
        if (confirm('Regenerate timetable with current settings?')) {
            this.previousStep(3);
            const startBtn = document.getElementById('startGenerationBtn');
            if (startBtn) startBtn.disabled = false;
            const progressSection = document.getElementById('progressSection');
            if (progressSection) progressSection.style.display = 'none';
            if (this.pollingInterval) clearInterval(this.pollingInterval);
            this.currentTaskId = null;
            this.generatedTimetableId = null;
        }
    }

    async downloadTimetable() {
        if (!this.generatedTimetableId) {
            showToast('No generated timetable available to download', 'warning');
            return;
        }

        try {
            const response = await authManager.authenticatedFetch(`/api/timetables/${this.generatedTimetableId}/download/pdf/`);
            if (!response.ok) throw new Error('Download failed');

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `timetable_${this.generatedTimetableId}.pdf`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url);
            showToast('Timetable downloaded', 'success');
        } catch (error) {
            console.error('Download error:', error);
            showToast('Download failed: ' + error.message, 'danger');
        }
    }

    async approveTimetable() {
        if (!this.generatedTimetableId) {
            showToast('No generated timetable to approve', 'warning');
            return;
        }

        const notes = document.getElementById('approvalNotes')?.value;
        if (!confirm(`Publish this timetable?${notes ? ` Notes: ${notes}` : ''}`)) return;

        try {
            const response = await authManager.authenticatedFetch(`/api/timetables/${this.generatedTimetableId}/publish/`, {
                method: 'POST',
                body: JSON.stringify({ notes })
            });
            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.message || 'Publishing failed');
            }
            showToast('Timetable approved and published!', 'success');
            setTimeout(() => window.location.href = `/timetable/${this.generatedTimetableId}/`, 2000);
        } catch (error) {
            console.error('Approval error:', error);
            showToast('Failed to publish: ' + error.message, 'danger');
        }
    }
}

// ============================================
// Global functions (for onclick handlers)
// ============================================
let timetableGenerator = null;

document.addEventListener('DOMContentLoaded', () => {
    if (document.querySelector('.generate-timetable-wrapper')) {
        timetableGenerator = new TimetableGenerator();
        timetableGenerator.init();
        // Expose the instance globally for inline handlers
        window.timetableGenerator = timetableGenerator;
    }
});

window.nextStep = function(step) { timetableGenerator?.nextStep(step); };
window.previousStep = function(step) { timetableGenerator?.previousStep(step); };
window.startGeneration = function() { timetableGenerator?.startGeneration(); };
window.regenerateTimetable = function() { timetableGenerator?.regenerateTimetable(); };
window.downloadTimetable = function() { timetableGenerator?.downloadTimetable(); };
window.approveTimetable = function() { timetableGenerator?.approveTimetable(); };

window.showConflictResolution = function(type) {
    const modal = document.getElementById('conflictResolutionModal');
    if (!modal) return;

    document.getElementById('conflictDetails').innerHTML = `<h5>${type}</h5><p class="text-muted small">Conflict details would appear here.</p>`;
    document.getElementById('resolutionOptions').innerHTML = `
        <div class="form-check"><input type="radio" name="resolution" id="opt1" class="form-check-input" checked><label for="opt1" class="form-check-label">Change venue</label></div>
        <div class="form-check"><input type="radio" name="resolution" id="opt2" class="form-check-input"><label for="opt2" class="form-check-label">Change time</label></div>
    `;
    modal.style.display = 'block';
    document.body.style.overflow = 'hidden';
};

window.applyResolution = function() {
    const selected = document.querySelector('input[name="resolution"]:checked');
    if (selected) showToast('Resolution applied successfully', 'success');
    closeModal('conflictResolutionModal');
};

window.closeModal = function(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.style.display = 'none';
        document.body.style.overflow = 'auto';
    }
};

window.updateRequestForm = function(value) {
    console.log('Request type changed to:', value);
};

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}