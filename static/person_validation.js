// Front-end (browser) validation of person data.
//
// The rules mirror the rules of the X-Road REST service example and are checked again by the client back-end
// (validation.py) and by the service itself. Browser validation only gives the user fast feedback: it can be
// bypassed, so it never replaces validation on the back-end and on the service side.
const PersonValidation = (function () {
    const NAME_LEN = 128;
    const PERSON_ID_PATTERN = /^[0-9]{13}$/;          // exactly 13 ASCII digits, no separators
    const DATE_PATTERN = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/; // YYYY-MM-DD
    // letters of any alphabet and apostrophe; parts separated by a single space or hyphen-minus (e.g. Smith-Jones)
    const NAME_PATTERN = /^[\p{L}']+(?:(?: |-)[\p{L}']+)*$/u;
    const GENDERS = ['male', 'female'];

    // Hints shown to the user (placeholders / help texts)
    const HINTS = {
        personId: '13 digits 0-9, e.g. 2024102412345',
        name: "Letters and apostrophe; single space or hyphen between parts, e.g. John, O'Neil or Mary Jane",
        surname: "Letters and apostrophe; single space or hyphen between parts, e.g. Smith or Smith-Jones",
        patronym: 'Optional; letters and apostrophe; single space or hyphen between parts',
        dateOfBirth: 'YYYY-MM-DD, not in the future',
        gender: 'male or female',
    };

    function today() {
        const d = new Date();
        const pad = n => String(n).padStart(2, '0');
        return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
    }

    function checkPersonId(value) {
        return PERSON_ID_PATTERN.test(value || '') ? [] : ['personId: must consist of exactly 13 digits 0-9'];
    }

    function checkName(field, value, required) {
        if (!value) {
            return required ? [`${field}: is required`] : [];
        }
        if ([...value].length > NAME_LEN) {
            return [`${field}: must be at most ${NAME_LEN} characters`];
        }
        return NAME_PATTERN.test(value) ? [] : [`${field}: must contain only letters and apostrophe; parts may be separated by a single space or hyphen`];
    }

    function checkDateOfBirth(value) {
        if (!DATE_PATTERN.test(value || '')) {
            return ['dateOfBirth: must be a date in format YYYY-MM-DD'];
        }
        const [y, m, d] = value.split('-').map(Number);
        const date = new Date(Date.UTC(y, m - 1, d));
        if (date.getUTCFullYear() !== y || date.getUTCMonth() !== m - 1 || date.getUTCDate() !== d) {
            return ['dateOfBirth: is not a valid calendar date'];
        }
        return value > today() ? ['dateOfBirth: cannot be in the future'] : [];
    }

    function checkGender(value) {
        return GENDERS.includes(value) ? [] : ['gender: must be either "male" or "female"'];
    }

    function validatePerson(p) {
        return [
            ...checkName('name', p.name, true),
            ...checkName('surname', p.surname, true),
            ...checkName('patronym', p.patronym, false),
            ...checkDateOfBirth(p.dateOfBirth),
            ...checkGender(p.gender),
            ...checkPersonId(p.personId),
        ];
    }

    function validateSearch(field, value) {
        switch (field) {
            case 'personId': return checkPersonId(value);
            case 'dateOfBirth': return checkDateOfBirth(value);
            case 'gender': return checkGender(value);
            case 'name': case 'surname': case 'patronym': return checkName(field, value, true);
            default: return ['Unknown search field'];
        }
    }

    // Format a JSON answer of the client back-end / service for display
    function formatResponse(data) {
        if (data && Array.isArray(data.errors)) {
            return `${data.message}: ${data.errors.join('; ')}`;
        }
        return JSON.stringify(data);
    }

    // Show the result of a fetch() call in a message box (works also for empty and non-JSON bodies)
    function showResponse(response, messageBox, successText, noChangeText) {
        const show = (text, cls) => {
            messageBox.textContent = text;
            messageBox.className = `alert ${cls}`;
            messageBox.style.display = 'block';
        };
        if (response.status === 200) {
            show(successText, 'alert-success');
            return;
        }
        if (response.status === 204) {
            show(noChangeText || 'No changes were made', 'alert-info');
            return;
        }
        response.text().then(text => {
            let msg = text;
            try { msg = formatResponse(JSON.parse(text)); } catch (e) { /* not JSON */ }
            show(`Error (HTTP ${response.status}): ${msg}`, 'alert-danger');
        });
    }

    function showErrors(errors, messageBox) {
        messageBox.textContent = `Please correct the data: ${errors.join('; ')}`;
        messageBox.className = 'alert alert-danger';
        messageBox.style.display = 'block';
    }

    return { HINTS, today, validatePerson, validateSearch, showResponse, showErrors };
})();
