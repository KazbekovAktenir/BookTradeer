document.addEventListener('DOMContentLoaded', () => {
    const signupForm = document.getElementById('signup-form'); // Изменил на signup-form

    document.querySelectorAll('.toggle-password[data-target]').forEach(button => {
        if (button.dataset.toggleBound === 'true') return;
        button.dataset.toggleBound = 'true';

        button.addEventListener('click', () => {
            const input = document.getElementById(button.dataset.target);
            if (!input) return;

            const shouldShow = input.type === 'password';
            input.type = shouldShow ? 'text' : 'password';
            button.setAttribute('aria-label', shouldShow ? 'Hide password' : 'Show password');
            button.classList.toggle('is-visible', shouldShow);
        });
    });

    if (signupForm) {
        if (signupForm.dataset.submitGuardBound === 'true') return;
        signupForm.dataset.submitGuardBound = 'true';

        let isSubmitting = false;
        const submitButton = signupForm.querySelector('button[type="submit"]');
        const defaultSubmitText = submitButton ? submitButton.textContent : '';

        const setSubmitting = (state) => {
            isSubmitting = state;
            signupForm.setAttribute('aria-busy', state ? 'true' : 'false');

            if (submitButton) {
                submitButton.disabled = state;
                submitButton.textContent = state ? (submitButton.dataset.loadingText || 'Please wait...') : defaultSubmitText;
            }
        };

        // Мапинг полей ошибок на реальные поля формы
        const fieldMapping = {
            'password2': 'password2',  // оставляем как есть для signup
            'password1': 'password1',
            'username': 'username',
            'email': 'email'
        };

        const clearErrors = () => {
            signupForm.querySelectorAll('.form-control').forEach(input => {
                input.classList.remove('is-invalid');
                input.style.borderColor = '';
                input.removeAttribute('aria-describedby');
            });
            signupForm.querySelectorAll('.error-message').forEach(el => el.remove());
        };

        const showFieldError = (fieldName, errorMessages) => {
            const actualField = fieldMapping[fieldName] || fieldName;
            const input = signupForm.querySelector(`[name="${actualField}"]`);
            
            if (input) {
                input.classList.add('is-invalid');
                input.style.borderColor = '';
                
                const errorDiv = document.createElement('div');
                errorDiv.className = 'error-message';
                errorDiv.id = `${actualField}-error`;
                errorDiv.textContent = Array.isArray(errorMessages) 
                    ? errorMessages.join(', ') 
                    : errorMessages;
                input.setAttribute('aria-describedby', errorDiv.id);
                
                const passwordWrapper = input.closest('.password-wrapper');
                if (passwordWrapper) {
                    passwordWrapper.insertAdjacentElement('afterend', errorDiv);
                } else {
                    input.insertAdjacentElement('afterend', errorDiv);
                }
            } else {
                console.warn(`Field ${actualField} not found for error:`, errorMessages);
            }
        };

        signupForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            if (isSubmitting) return;

            clearErrors();
            setSubmitting(true);

            const url = signupForm.getAttribute('action');
            const formData = new FormData(signupForm);
            let shouldKeepDisabled = false;

            try {
                const response = await fetch(url, {
                    method: 'POST',
                    body: formData,
                    headers: {
                        'X-CSRFToken': formData.get('csrfmiddlewaretoken')
                    }
                });

                const result = await response.json();

                // Успешная регистрация
                if (response.ok && result.status === 'success') {
                    shouldKeepDisabled = true;
                    showToast(result.message || 'Registration successful!', 'success');
                    setTimeout(() => {
                        window.location.href = '/login/'; // или куда нужно
                    }, 1500);
                } 
                // Ошибка валидации
                else if (result.status === 'error') {
                    if (result.errors) {
                        // Подсвечиваем поля с ошибками
                        let hasFieldErrors = false;
                        
                        // Обрабатываем ошибки по полям
                        for (const field in result.errors) {
                            const fieldErrors = result.errors[field];
                            showFieldError(field, fieldErrors);
                            hasFieldErrors = true;
                        }
                        
                        // Показываем общий тост
                        if (hasFieldErrors) {
                            showToast('Please correct the errors in the form', 'warning');
                        } else {
                            showToast(result.message || 'Registration failed', 'error');
                        }
                    } 
                    // Общая ошибка без полей
                    else if (result.message) {
                        showToast(result.message, 'error');
                    }
                }

            } catch (error) {
                console.error('Network error:', error);
                showToast('A network error occurred. Please try again.', 'error');
            } finally {
                if (!shouldKeepDisabled) {
                    setSubmitting(false);
                }
            }
        });
    }
});
