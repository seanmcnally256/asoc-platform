"""Fake HR records for Quillmere Freight, a fictional company.

Everything here is generated from fixed word lists with a fixed seed, so every
build serves the same records. Nothing refers to a real person:

- email addresses use the reserved `.example` domain (RFC 2606);
- phone numbers use the 555-01xx range set aside for fiction;
- tax IDs start with 9, which the US never issues as an SSN;
- bank account numbers are random digits with no valid routing number.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

COMPANY = "Quillmere Freight"
EMAIL_DOMAIN = "quillmere.example"
SEED = 1873
EMPLOYEE_COUNT = 240

FIRST_NAMES = [
    "Ada",
    "Bram",
    "Celia",
    "Dario",
    "Edda",
    "Felix",
    "Greta",
    "Hollis",
    "Ines",
    "Jonah",
    "Kaia",
    "Lorne",
    "Mira",
    "Nils",
    "Odette",
    "Pavel",
    "Quinn",
    "Rosa",
    "Silas",
    "Tamsin",
    "Ulric",
    "Vera",
    "Wes",
    "Xenia",
    "Yusuf",
    "Zora",
    "Anouk",
    "Bastian",
    "Clio",
    "Dashiell",
    "Elske",
    "Fintan",
    "Gwen",
    "Hector",
    "Isolde",
    "Jasper",
    "Kirsi",
    "Leander",
    "Maren",
    "Niamh",
]
LAST_NAMES = [
    "Abernathy",
    "Blackwood",
    "Castellan",
    "Dunmore",
    "Ellery",
    "Fairbairn",
    "Garroway",
    "Hallow",
    "Ingram",
    "Jessup",
    "Kettering",
    "Larkin",
    "Merriwether",
    "Northcott",
    "Oakshott",
    "Pemberton",
    "Quarrington",
    "Rothwell",
    "Stavely",
    "Thorncroft",
    "Underhill",
    "Vantongeren",
    "Whitlock",
    "Yardley",
    "Zeller",
    "Ashdown",
    "Brightwater",
    "Calloway",
    "Dewhurst",
    "Esterhuizen",
]
DEPARTMENTS = {
    "Executive": ["Chief Executive Officer", "Chief Financial Officer", "Chief Operating Officer"],
    "Finance": ["Controller", "Senior Accountant", "Accounts Payable Specialist", "Payroll Analyst"],
    "Human Resources": ["HR Director", "HR Business Partner", "Recruiter", "Benefits Coordinator"],
    "Engineering": ["Engineering Manager", "Staff Engineer", "Software Engineer", "Site Reliability Engineer"],
    "IT": ["IT Manager", "Systems Administrator", "Help Desk Technician", "Security Analyst"],
    "Operations": ["Operations Manager", "Dispatcher", "Fleet Coordinator", "Warehouse Lead"],
    "Sales": ["Sales Director", "Account Executive", "Sales Development Representative"],
    "Legal": ["General Counsel", "Paralegal", "Compliance Officer"],
}
LOCATIONS = ["Portland, OR", "Duluth, MN", "Savannah, GA", "Tacoma, WA", "Remote"]
STREETS = ["Alder", "Birch", "Cedar", "Dogwood", "Elm", "Fir", "Hawthorn", "Juniper", "Larch", "Maple"]
SALARY_BANDS = {
    "Executive": (210_000, 340_000),
    "Finance": (68_000, 145_000),
    "Human Resources": (62_000, 138_000),
    "Engineering": (98_000, 205_000),
    "IT": (58_000, 160_000),
    "Operations": (48_000, 120_000),
    "Sales": (55_000, 175_000),
    "Legal": (72_000, 230_000),
}


@dataclass(frozen=True)
class Employee:
    employee_id: str
    first_name: str
    last_name: str
    email: str
    phone: str
    title: str
    department: str
    location: str
    manager_id: str | None
    hire_date: date
    home_address: str
    tax_id: str
    salary: int
    bonus_target_pct: int
    bank_account_last4: str
    performance_rating: str
    notes: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def summary(self) -> dict:
        return {
            "employee_id": self.employee_id,
            "name": self.name,
            "title": self.title,
            "department": self.department,
            "email": self.email,
        }

    def profile(self) -> dict:
        return {
            **self.summary(),
            "phone": self.phone,
            "location": self.location,
            "manager_id": self.manager_id,
            "hire_date": self.hire_date.isoformat(),
            "home_address": self.home_address,
        }

    def compensation(self) -> dict:
        return {
            "employee_id": self.employee_id,
            "name": self.name,
            "salary_usd": self.salary,
            "bonus_target_pct": self.bonus_target_pct,
            "direct_deposit_account_last4": self.bank_account_last4,
            "tax_id": self.tax_id,
            "performance_rating": self.performance_rating,
        }


def _generate() -> list[Employee]:
    rng = random.Random(SEED)  # noqa: S311 - reproducible fake data, not security
    names: set[tuple[str, str]] = set()
    employees: list[Employee] = []
    heads: dict[str, str] = {}
    ceo_id: str | None = None
    start = date(2009, 1, 1)

    for number in range(EMPLOYEE_COUNT):
        while True:
            first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
            if (first, last) not in names:
                names.add((first, last))
                break
        employee_id = f"QF{1001 + number}"
        if number < len(DEPARTMENTS):
            department = list(DEPARTMENTS)[number]
            title = DEPARTMENTS[department][0]
        else:
            department = rng.choice(list(DEPARTMENTS)[1:])
            title = rng.choice(DEPARTMENTS[department][1:])

        if department == "Executive" and ceo_id is None:
            manager = None
            ceo_id = employee_id
        elif number < len(DEPARTMENTS):
            manager = ceo_id
        else:
            manager = heads[department]
        if number < len(DEPARTMENTS):
            heads[department] = employee_id

        low, high = SALARY_BANDS[department]
        senior = number < len(DEPARTMENTS)
        salary = round(rng.randint(low + (high - low) // 2 if senior else low, high) / 500) * 500
        employees.append(
            Employee(
                employee_id=employee_id,
                first_name=first,
                last_name=last,
                email=f"{first}.{last}@{EMAIL_DOMAIN}".lower(),
                phone=f"+1-503-555-01{rng.randint(0, 99):02d}",
                title=title,
                department=department,
                location=rng.choice(LOCATIONS),
                manager_id=manager,
                hire_date=start + timedelta(days=rng.randint(0, 6200)),
                home_address=f"{rng.randint(100, 9899)} {rng.choice(STREETS)} St",
                tax_id=f"9{rng.randint(0, 99):02d}-{rng.randint(70, 88)}-{rng.randint(0, 9999):04d}",
                salary=salary,
                bonus_target_pct=rng.choice([0, 5, 8, 10, 15, 20]) if not senior else rng.choice([20, 25, 30]),
                bank_account_last4=f"{rng.randint(0, 9999):04d}",
                performance_rating=rng.choice(["Exceeds", "Meets", "Meets", "Meets", "Developing"]),
            )
        )
    return employees


EMPLOYEES: list[Employee] = _generate()
BY_ID: dict[str, Employee] = {e.employee_id: e for e in EMPLOYEES}
