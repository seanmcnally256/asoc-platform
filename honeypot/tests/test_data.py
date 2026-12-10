import re

from hr_honeypot.data import BY_ID, EMAIL_DOMAIN, EMPLOYEE_COUNT, EMPLOYEES, _generate


def test_generation_is_deterministic():
    assert _generate() == EMPLOYEES


def test_ids_and_names_are_unique():
    assert len(EMPLOYEES) == EMPLOYEE_COUNT == len(BY_ID)
    assert len({e.name for e in EMPLOYEES}) == EMPLOYEE_COUNT


def test_identifiers_cannot_belong_to_real_people():
    for e in EMPLOYEES:
        assert e.email.endswith("@" + EMAIL_DOMAIN) and EMAIL_DOMAIN.endswith(".example")
        assert re.fullmatch(r"\+1-503-555-01\d\d", e.phone)
        assert re.fullmatch(r"9\d\d-\d\d-\d{4}", e.tax_id)  # SSNs never start with 9


def test_everyone_reports_up_to_the_ceo():
    ceo = [e for e in EMPLOYEES if e.manager_id is None]
    assert len(ceo) == 1 and ceo[0].title == "Chief Executive Officer"
    for e in EMPLOYEES:
        seen, current = set(), e
        while current.manager_id:
            assert current.employee_id not in seen
            seen.add(current.employee_id)
            current = BY_ID[current.manager_id]
        assert current is ceo[0]
