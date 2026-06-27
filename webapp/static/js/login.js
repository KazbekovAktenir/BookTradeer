document.addEventListener('DOMContentLoaded', function () {
    const form = document.getElementById('login-form');
    if (!form) return;
    if (form.dataset.submitGuardBound === 'true') return;
    form.dataset.submitGuardBound = 'true';

    let isSubmitting = false;
    const submitButton = form.querySelector('button[type="submit"]');
    const defaultSubmitText = submitButton ? submitButton.textContent : '';

    const setSubmitting = (state) => {
        isSubmitting = state;
        form.setAttribute('aria-busy', state ? 'true' : 'false');

        if (submitButton) {
            submitButton.disabled = state;
            submitButton.textContent = state ? (submitButton.dataset.loadingText || 'Please wait...') : defaultSubmitText;
        }
    };

    // ===== TOGGLE PASSWORD VISIBILITY =====
    const togglePasswordBtn = form.querySelector('.toggle-password');
    const passwordInput = form.querySelector('input[name="password"]');

    if (togglePasswordBtn && passwordInput) {
        const eyeIcon = togglePasswordBtn.querySelector('.eye-icon');
        const eyeOffIcon = togglePasswordBtn.querySelector('.eye-off-icon');

        togglePasswordBtn.addEventListener('click', function () {
            const isPassword = passwordInput.type === 'password';

            passwordInput.type = isPassword ? 'text' : 'password';

            if (isPassword) {
                eyeIcon.style.display = 'none';
                eyeOffIcon.style.display = 'block';
                togglePasswordBtn.setAttribute('aria-label', 'Hide password');
            } else {
                eyeIcon.style.display = 'block';
                eyeOffIcon.style.display = 'none';
                togglePasswordBtn.setAttribute('aria-label', 'Show password');
            }
        });
    }

    // Очистка ошибок
    const clearErrors = () => {
        form.querySelectorAll('.form-control').forEach(input => {
            input.classList.remove('is-invalid');
            input.style.borderColor = '';
            input.removeAttribute('aria-describedby');
        });
        form.querySelectorAll('.error-message').forEach(el => el.remove());
    };

    // Показать ошибку на поле
    const showFieldError = (fieldName, messages) => {
        const input = form.querySelector(`[name="${fieldName}"]`);
        if (!input) return;

        input.classList.add('is-invalid');
        input.style.borderColor = '';

        const errorDiv = document.createElement('div');
        errorDiv.className = 'error-message';
        errorDiv.id = `${fieldName}-error`;
        errorDiv.textContent = Array.isArray(messages) ? messages.join(', ') : messages;
        input.setAttribute('aria-describedby', errorDiv.id);

        const passwordWrapper = input.closest('.password-wrapper');
        if (passwordWrapper) {
            passwordWrapper.insertAdjacentElement('afterend', errorDiv);
            return;
        }

        input.insertAdjacentElement('afterend', errorDiv);
    };

    form.addEventListener('submit', async function (e) {
        e.preventDefault();
        if (isSubmitting) return;

        clearErrors();
        setSubmitting(true);

        const formData = new FormData(form);
        const url = form.getAttribute('action') || window.location.pathname;
        let shouldKeepDisabled = false;

        try {
            const response = await fetch(url, {
                method: 'POST',
                body: formData,
                headers: {
                    'X-CSRFToken': formData.get('csrfmiddlewaretoken'),
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            const result = await response.json();

            if (response.ok && result.status === 'success') {
                shouldKeepDisabled = true;
                showToast(result.message || 'Login successful!', 'success');
                setTimeout(() => {
                    window.location.href = result.redirect || '/home/';
                }, 1000);
            } else {
                const message = result.message || 'Login failed';
                showToast(message, 'error');

                if (result.errors) {
                    for (const field in result.errors) {
                        showFieldError(field, result.errors[field]);
                    }
                }
            }

        } catch (error) {
            console.error('Error:', error);
            showToast('Network error. Please try again.', 'error');
        } finally {
            if (!shouldKeepDisabled) {
                setSubmitting(false);
            }
        }
    });
});
