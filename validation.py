# Back-end validation of the data received from the browser, performed BEFORE anything is sent to X-Road.
#
# The rules mirror the rules of the X-Road REST service example (models/person.py and utils/definitions.py there).
# The same rules are also checked in the browser (static/person_validation.js). Validation is intentionally repeated
# on every side: the browser can be bypassed (e.g. with curl), so the client back-end must validate as well, and the
# service validates everything again on its side regardless of what clients do.
import datetime
import re

NAME_LEN = 128
SURNAME_LEN = 128
PATRONYM_LEN = 128
PERSON_ID_LEN = 13
PERSON_ID_PATTERN = r'^[0-9]{13}$'  # exactly 13 ASCII digits, no separators
NAME_SEPARATOR_PATTERN = r'[ -]'  # single space or hyphen-minus (U+002D) between parts of a compound name
DATE_PATTERN = r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'  # YYYY-MM-DD (format sent by the browser date input)
GENDERS = ('male', 'female')

# Fields that can be used for searching (path /person/{field}/{value} of the service)
SEARCH_FIELDS = ('personId', 'name', 'surname', 'patronym', 'dateOfBirth', 'gender')


class ValidationError(Exception):
    def __init__(self, errors: list):
        super().__init__('; '.join(errors))
        self.errors = errors


def check_person_id(value) -> list:
    if not isinstance(value, str) or not re.fullmatch(PERSON_ID_PATTERN, value):
        return [f'personId: must consist of exactly {PERSON_ID_LEN} digits 0-9 (e.g. 2024102412345)']
    return []


def check_name(field: str, value, max_len: int, required: bool) -> list:
    # Same rule as the service: letters of any alphabet (Latin, Cyrillic, ...) and apostrophe; parts of a compound
    # name may be separated by a single space or hyphen (e.g. "Mary Jane", "Smith-Jones"). No digits, no leading,
    # trailing or repeated separators.
    if value is None or value == '':
        return [f'{field}: is required'] if required else []
    if not isinstance(value, str):
        return [f'{field}: must be a string']
    if len(value) > max_len:
        return [f'{field}: must be at most {max_len} characters']
    parts = re.split(NAME_SEPARATOR_PATTERN, value)
    if not all(part and all(char.isalpha() or char == "'" for char in part) for part in parts):
        return [f'{field}: must contain only letters and apostrophe; parts may be separated by a single space or hyphen']
    return []


def check_date_of_birth(value) -> list:
    if not isinstance(value, str) or not re.fullmatch(DATE_PATTERN, value):
        return ['dateOfBirth: must be a date in format YYYY-MM-DD']
    try:
        parsed = datetime.date.fromisoformat(value)
    except ValueError:
        return ['dateOfBirth: is not a valid calendar date']
    if parsed > datetime.date.today():
        return ['dateOfBirth: cannot be in the future']
    return []


def check_gender(value) -> list:
    if value not in GENDERS:
        return ['gender: must be either "male" or "female"']
    return []


def validate_person(data, for_update: bool = False) -> dict:
    # Validate a person record (create or edit) and return a clean payload containing only the service fields
    if not isinstance(data, dict):
        raise ValidationError(['request body must be a JSON object'])

    errors = []
    errors += check_name('name', data.get('name'), NAME_LEN, required=True)
    errors += check_name('surname', data.get('surname'), SURNAME_LEN, required=True)
    errors += check_name('patronym', data.get('patronym'), PATRONYM_LEN, required=False)
    errors += check_date_of_birth(data.get('dateOfBirth'))
    errors += check_gender(data.get('gender'))
    errors += check_person_id(data.get('personId'))
    if errors:
        raise ValidationError(errors)

    payload = {
        'name': data['name'],
        'surname': data['surname'],
        'dateOfBirth': data['dateOfBirth'],
        'gender': data['gender'],
        'personId': data['personId'],
    }
    patronym = data.get('patronym')
    if patronym:
        payload['patronym'] = patronym
    elif for_update:
        # On edit an empty patronym clears the stored value; on create the field is omitted
        # (the service does not accept an explicit null)
        payload['patronym'] = ''
    return payload


def validate_search(field, value) -> tuple:
    # Validate a search request: the field must be one of SEARCH_FIELDS and the value must match that field's rules
    if field not in SEARCH_FIELDS:
        raise ValidationError([f'search field must be one of: {", ".join(SEARCH_FIELDS)}'])
    if field == 'personId':
        errors = check_person_id(value)
    elif field == 'dateOfBirth':
        errors = check_date_of_birth(value)
    elif field == 'gender':
        errors = check_gender(value)
    else:
        max_len = {'name': NAME_LEN, 'surname': SURNAME_LEN, 'patronym': PATRONYM_LEN}[field]
        errors = check_name(field, value, max_len, required=True)
    if errors:
        raise ValidationError(errors)
    return field, value


def validate_delete(data) -> str:
    # Validate a delete request and return the personId
    if not isinstance(data, dict):
        raise ValidationError(['request body must be a JSON object'])
    errors = check_person_id(data.get('personId'))
    if errors:
        raise ValidationError(errors)
    return data['personId']
