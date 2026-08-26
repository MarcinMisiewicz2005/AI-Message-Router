from enum import StrEnum


class Department(StrEnum):
    """Routing targets; the mailbox address is derived from the value."""

    HUMAN_RESOURCES = "human-resources"
    KADRY = "kadry"
    HELP_DESK = "help-desk"
    IT = "it"
    OTHER = "other"

    @property
    def address(self) -> str:
        # Built here so the model never supplies a raw mailbox.
        return f"{self.value}@example.com"


# Scope and exclusions only. The model sees Polish requests; the guide stays in English
# so it decides by situation instead of matching a word list.
DESCRIPTIONS: dict[Department, str] = {
    Department.HUMAN_RESOURCES: (
        "The employment relationship: hiring, a new person's first days, leaving the "
        "company, changing how many hours the contract covers, pay talks, promotions, "
        "perks (sports or gym membership), a course the company should pay for, yearly "
        "reviews, and complaints about how a manager treats someone. "
        "Not time away from work, not this month's pay hitting the bank, and not a letter "
        "a bank or tax office needs to prove someone works here - those are kadry."
    ),
    Department.KADRY: (
        "Attendance and payroll paperwork: not being at work, sick days, hours in the "
        "clock system, forms for a business trip, pay that did or did not arrive, "
        "payslips, and an official letter proving employment for a bank or the tax office. "
        "Not gym memberships, not showing a new hire around, not changing contracted "
        "hours as a career decision, and not a TLS certificate on a website."
    ),
    Department.HELP_DESK: (
        "One person's device or office software: a workstation, screen, printer, work "
        "phone, mouse, an office suite or mail/chat client that fails for that user, a "
        "password or PIN they cannot use, speakers on a docking station. If only that "
        "person is stuck, it stays here. "
        "Not a network outage for a whole floor, not a shared database, not buying "
        "software for a team, not a security trick - those are it. Not furniture, "
        "heating or plumbing - those are other."
    ),
    Department.IT: (
        "Shared systems and security: remote access into the office network, servers, "
        "databases, code hosting, team-wide tools, buying software for a group, a "
        "certificate on an internal website, wifi or network that is down for more than "
        "one desk. Also anyone trying to harvest logins, passwords or SMS codes, by mail "
        "or by phone. "
        "Not an office program crashing for a single user, not one phone or dock speaker "
        "- those are help-desk. Not a paper for a bank - that is kadry."
    ),
    Department.OTHER: (
        "The building and everything that is not people-ops, payroll or computing: "
        "plumbing, heating, furniture, windows, blinds, lighting, lifts, kitchen "
        "supplies, catering, a badge so someone can pass the gate, parking, invoices, "
        "legal notes. "
        "A speaker attached to a PC dock is help-desk. A login scam is it."
    ),
}


def routing_guide() -> str:
    """Bullet list injected into the agent instructions."""
    return "\n".join(f"- {d.value}: {DESCRIPTIONS[d]}" for d in Department)
