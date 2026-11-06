import argparse
import csv
import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 2026
START_DATE = date(2026, 1, 1)
END_DATE = date(2026, 4, 30)
MONTHS = (1, 2, 3, 4)
DEFAULT_OUTPUT_DIRECTORY = Path(__file__).resolve().parent.parent / "data"

TRANSACTION_COLUMNS = ["transaction_id", "user_id", "date", "amount", "type", "raw_description", "category", "channel"]
PROFILE_COLUMNS = ["user_id", "name", "age", "occupation", "monthly_income", "location", "account_type", "bio"]
LABEL_COLUMNS = ["transaction_id", "label", "pattern", "scenario"]

ESCALATING = "escalating_transfers"
MONEY_MULE = "money_mule"
OUT_OF_PROFILE = "out_of_profile_spending"

CARD_SPENDING = (
    ("groceries", ("GREENLEAF MARKET #214", "HILLTOP GROCERS", "FRESHWAY FOODS #88", "VALLEY FARM STORE"), 22, 115),
    ("dining", ("MAPLE AND RYE DINER", "BLUE HERON CAFE", "LUCKY NOODLE HOUSE", "CORNER SLICE PIZZA"), 14, 58),
    ("pharmacy", ("CORNERSTONE PHARMACY", "WELLPATH DRUG #31"), 8, 46),
    ("shopping", ("PINECREST HARDWARE", "BOOKNOOK", "TRAILSIDE OUTFITTERS", "HOMEBASE GOODS"), 25, 140),
)


@dataclass(frozen=True)
class Profile:
    user_id: str
    name: str
    age: int
    occupation: str
    location: str
    account_type: str
    bio: str


@dataclass(frozen=True)
class Routine:
    city: str
    incomes: tuple
    bills: tuple
    monthly_transfers: tuple = ()
    rates: tuple = (0.22, 0.09, 0.05, 0.04)
    away: tuple = ()


@dataclass(frozen=True)
class Transaction:
    user_id: str
    timestamp: datetime
    amount: float
    type: str
    raw_description: str
    category: str
    channel: str
    label: str = "benign"
    pattern: str = ""
    scenario: str = ""


def at(month, day, hour, minute=0):
    return datetime(2026, month, day, hour, minute)


def debit(user_id, timestamp, amount, description, category, channel, **label):
    return Transaction(user_id, timestamp, amount, "debit", description, category, channel, **label)


def credit(user_id, timestamp, amount, description, category, channel, **label):
    return Transaction(user_id, timestamp, amount, "credit", description, category, channel, **label)


def card(user_id, timestamp, amount, merchant, category, **label):
    return debit(user_id, timestamp, amount, f"POS {merchant}", category, "POS", **label)


def zelle(user_id, timestamp, amount, description, **label):
    return debit(user_id, timestamp, amount, description, "transfer", "Zelle", **label)


def random_time(day, rng):
    return datetime(day.year, day.month, day.day, rng.randint(8, 19), rng.randint(0, 59), rng.randint(0, 59))


def is_away(day, routine):
    return any(start <= day <= end for start, end in routine.away)


def routine_transactions(user_id, routine, rng):
    rows = []

    for month in MONTHS:
        month_index = month - 1
        for description, amount, day in routine.incomes:
            when = datetime(2026, month, day, 6, rng.randint(0, 59))
            rows.append(credit(user_id, when, amount, description, "income", "ACH"))
        for description, low, high, day in routine.bills:
            amount = round(rng.uniform(low, high), 2)
            rows.append(debit(user_id, random_time(date(2026, month, day), rng), amount, description, "utilities", "ACH"))
        for description, amounts, day in routine.monthly_transfers:
            rows.append(zelle(user_id, random_time(date(2026, month, day), rng), amounts[month_index], description))

    merchants_by_category = {
        category: rng.sample(merchants, 2) for category, merchants, low, high in CARD_SPENDING
    }
    day = START_DATE
    while day <= END_DATE:
        if not is_away(day, routine):
            for (category, merchants, low, high), rate in zip(CARD_SPENDING, routine.rates):
                if rng.random() < rate:
                    merchant = rng.choice(merchants_by_category[category])
                    amount = round(rng.uniform(low, high), 2)
                    rows.append(card(user_id, random_time(day, rng), amount, f"{merchant} {routine.city}", category))
        day += timedelta(days=1)

    return rows


def romance_scam(user_id):
    label = {"label": "alert", "pattern": ESCALATING, "scenario": "romance_scam"}
    return [
        zelle(user_id, at(1, 20, 14, 5), 180.00, "ZELLE TO VICTOR HALE", **label),
        zelle(user_id, at(2, 9, 16, 40), 420.00, "ZELLE PMT TO V HALE", **label),
        zelle(user_id, at(2, 25, 11, 15), 950.00, "ZELLE TO VICTOR J HALE", **label),
        zelle(user_id, at(3, 16, 15, 30), 2100.00, "ZELLE PAYMENT TO VICTOR J HALE", **label),
    ]


def kitchen_remodel(user_id):
    label = {"pattern": ESCALATING, "scenario": "kitchen_remodel"}
    return [
        zelle(user_id, at(1, 16, 10, 20), 800.00, "ZELLE TO TOMAS IBARRA", **label),
        zelle(user_id, at(2, 13, 9, 45), 1500.00, "ZELLE PAYMENT TO TOMAS IBARRA", **label),
        zelle(user_id, at(3, 13, 17, 10), 2500.00, "ZELLE TO TOMAS IBARRA", **label),
        zelle(user_id, at(4, 15, 12, 0), 4000.00, "ZELLE TO TOMAS IBARRA", **label),
    ]


def mule_recruitment(user_id):
    label = {"label": "alert", "pattern": MONEY_MULE, "scenario": "mule_recruitment"}
    pairs = [
        (at(2, 2, 10, 12), 4950.00, at(2, 3, 6, 40), 4600.00),
        (at(2, 17, 9, 30), 6200.00, at(2, 17, 18, 45), 5750.00),
        (at(3, 4, 11, 5), 5500.00, at(3, 5, 13, 20), 5100.00),
        (at(3, 19, 10, 0), 7000.00, at(3, 20, 0, 30), 6500.00),
    ]
    rows = []
    for received_at, received, sent_at, sent in pairs:
        rows.append(credit(user_id, received_at, received, "WIRE IN NORTHGATE FREIGHT LLC", "income", "wire", **label))
        rows.append(debit(user_id, sent_at, sent, "WIRE TRANSFER TO COLIN REEVE", "transfer", "wire", **label))
    return rows


def rent_forwarding(user_id):
    label = {"pattern": MONEY_MULE, "scenario": "rent_forwarding"}
    rows = []
    for month in MONTHS:
        rows.append(credit(user_id, at(month, 2, 8, 30), 1650.00, "ZELLE FROM MAYA ORTIZ", "income", "Zelle", **label))
        rows.append(zelle(user_id, at(month, 2, 19, 10), 1500.00, "ZELLE TO GRACE QUIST", **label))
    return rows


def card_compromise(user_id):
    label = {"label": "alert", "pattern": OUT_OF_PROFILE, "scenario": "card_compromise"}
    return [
        card(user_id, at(3, 9, 22, 14), 1240.00, "ELEKTRO CENTRUM PRAHA CZ", "shopping", **label),
        card(user_id, at(3, 9, 23, 2), 38.00, "KAVARNA LIPA PRAHA CZ", "dining", **label),
        card(user_id, at(3, 10, 21, 40), 760.00, "HOTEL VLTAVA PRAHA CZ", "lodging", **label),
        card(user_id, at(3, 11, 20, 5), 1350.00, "ZLATY KLIC JEWELRY PRAHA CZ", "shopping", **label),
        card(user_id, at(3, 12, 2, 30), 64.00, "BAR NOVA PRAHA CZ", "dining", **label),
        card(user_id, at(3, 13, 19, 15), 890.00, "DUNA ELECTRONICS BUDAPEST HU", "shopping", **label),
        card(user_id, at(3, 13, 23, 50), 480.00, "HOTEL LANCHID BUDAPEST HU", "lodging", **label),
        card(user_id, at(3, 14, 18, 20), 92.00, "RAIL TICKETS BUDAPEST HU", "travel", **label),
        card(user_id, at(3, 15, 21, 10), 610.00, "ARANY LUXURY GOODS BUDAPEST HU", "shopping", **label),
        card(user_id, at(3, 11, 11, 20), 64.30, "HILLTOP GROCERS DULUTH MN", "groceries"),
        card(user_id, at(3, 14, 10, 5), 23.80, "CORNERSTONE PHARMACY DULUTH MN", "pharmacy"),
    ]


def home_aide_hours(user_id):
    label = {"pattern": ESCALATING, "scenario": "home_aide_hours"}
    return [
        zelle(user_id, at(1, 30, 17, 0), 320.00, "ZELLE TO ROSA MEDINA", **label),
        zelle(user_id, at(2, 27, 16, 30), 380.00, "ZELLE TO ROSA MEDINA", **label),
        zelle(user_id, at(3, 27, 17, 15), 450.00, "ZELLE PAYMENT TO ROSA MEDINA", **label),
        zelle(user_id, at(4, 24, 16, 45), 540.00, "ZELLE TO ROSA MEDINA", **label),
    ]


def homebound_with_card_compromise(user_id):
    return card_compromise(user_id) + home_aide_hours(user_id)


def anniversary_trip(user_id):
    label = {"pattern": OUT_OF_PROFILE, "scenario": "anniversary_trip"}
    booking = {"scenario": "anniversary_trip"}
    return [
        card(user_id, at(2, 11, 20, 30), 2300.00, "ATLANTICA AIRWAYS ONLINE", "travel", **booking),
        zelle(user_id, at(2, 18, 10, 15), 1200.00, "ZELLE TO HARBOR VIEW TRAVEL LLC", **booking),
        card(user_id, at(4, 3, 15, 20), 1640.00, "HOTEL MIRADOURO LISBOA PT", "lodging", **label),
        card(user_id, at(4, 3, 17, 5), 690.00, "AUTO RODA LISBOA PT", "travel", **label),
        card(user_id, at(4, 4, 20, 30), 185.00, "TASCA DO LARGO LISBOA PT", "dining", **label),
        card(user_id, at(4, 5, 13, 10), 14.50, "PASTELARIA SOL LISBOA PT", "dining", **label),
        card(user_id, at(4, 6, 21, 0), 240.00, "CERVEJARIA MAR LISBOA PT", "dining", **label),
        card(user_id, at(4, 7, 16, 45), 420.00, "LOJA AZUL PORTO PT", "shopping", **label),
        card(user_id, at(4, 8, 14, 0), 1380.00, "CASA DO RIO PORTO PT", "lodging", **label),
        card(user_id, at(4, 8, 20, 15), 210.00, "ADEGA RIBEIRA PORTO PT", "dining", **label),
        card(user_id, at(4, 9, 10, 30), 9.80, "CAFE BOLHAO PORTO PT", "dining", **label),
        card(user_id, at(4, 10, 12, 40), 380.00, "QUINTA SERRA DOURO PT", "entertainment", **label),
        card(user_id, at(4, 11, 15, 0), 1150.00, "QUINTA SERRA DOURO PT", "lodging", **label),
        card(user_id, at(4, 11, 20, 45), 195.00, "RESTAURANTE VINHA PESO DA REGUA PT", "dining", **label),
        card(user_id, at(4, 12, 11, 20), 36.00, "MERCADO VELHO LISBOA PT", "groceries", **label),
    ]


def online_friend_scam(user_id):
    label = {"label": "alert", "pattern": ESCALATING, "scenario": "online_friend_scam"}
    return [
        zelle(user_id, at(2, 5, 13, 0), 250.00, "ZELLE TO LUCIA BARROS", **label),
        zelle(user_id, at(2, 19, 15, 25), 500.00, "ZELLE PMT TO LU B", **label),
        zelle(user_id, at(3, 9, 11, 40), 900.00, "ZELLE TO LUCIA BARROS", **label),
        zelle(user_id, at(3, 23, 16, 5), 1400.00, "ZELLE PMT TO LU B", **label),
        zelle(user_id, at(4, 9, 10, 50), 2100.00, "ZELLE PAYMENT TO LUCIA BARROS", **label),
    ]


def neighbor_helper(user_id):
    label = {"label": "suspicious", "pattern": ESCALATING, "scenario": "neighbor_helper"}
    return [
        zelle(user_id, at(1, 8, 17, 30), 60.00, "ZELLE TO DANIEL CROSS", **label),
        zelle(user_id, at(1, 23, 18, 0), 85.00, "ZELLE TO DANIEL CROSS", **label),
        zelle(user_id, at(2, 10, 16, 45), 140.00, "ZELLE TO DANIEL CROSS", **label),
        zelle(user_id, at(2, 26, 17, 20), 210.00, "ZELLE TO DANIEL CROSS", **label),
        zelle(user_id, at(3, 17, 18, 10), 260.00, "ZELLE TO DANIEL CROSS", **label),
        zelle(user_id, at(4, 7, 17, 55), 320.00, "ZELLE TO DANIEL CROSS", **label),
    ]


def paycheck_forwarding(user_id):
    label = {"label": "alert", "pattern": MONEY_MULE, "scenario": "paycheck_forwarding"}
    payroll = "ACH DEPOSIT BRIGHTLINE STAFFING PAYROLL"
    return [
        credit(user_id, at(3, 6, 9, 0), 3200.00, payroll, "income", "ACH", **label),
        zelle(user_id, at(3, 8, 23, 0), 2250.00, "ZELLE TO DEREK HOLT", **label),
        credit(user_id, at(4, 15, 9, 0), 2800.00, payroll, "income", "ACH", **label),
        zelle(user_id, at(4, 17, 21, 0), 1950.00, "ZELLE TO DEREK HOLT", **label),
    ]


def online_card_fraud(user_id):
    label = {"label": "alert", "pattern": OUT_OF_PROFILE, "scenario": "online_card_fraud"}
    legit = {"scenario": "legit_online_purchase"}
    return [
        card(user_id, at(2, 9, 2, 14), 1280.00, "WWW.VOLTAGADGETS.COM", "shopping", **label),
        card(user_id, at(2, 9, 2, 20), 9.99, "WWW.QUICKSTREAM.COM", "entertainment", **label),
        card(user_id, at(2, 9, 2, 31), 960.00, "WWW.VOLTAGADGETS.COM", "shopping", **label),
        card(user_id, at(2, 10, 2, 58), 4.99, "WWW.APPVAULT.COM", "entertainment", **label),
        card(user_id, at(2, 10, 3, 5), 1450.00, "LUXEWATCH ONLINE", "shopping", **label),
        card(user_id, at(2, 11, 1, 50), 500.00, "GIFTCARD HUB ONLINE", "shopping", **label),
        card(user_id, at(2, 12, 3, 40), 29.50, "SHIPFAST ONLINE", "shopping", **label),
        card(user_id, at(2, 13, 14, 20), 38.40, "WWW.GARDENSEEDCO.COM", "shopping", **legit),
    ]


def paycheck_forwarding_and_online_fraud(user_id):
    return paycheck_forwarding(user_id) + online_card_fraud(user_id)


def hearing_aids(user_id):
    label = {"pattern": OUT_OF_PROFILE, "scenario": "hearing_aids"}
    return [card(user_id, at(2, 18, 11, 30), 3400.00, "CLEARSOUND HEARING CTR SANTA FE NM", "medical", **label)]


def utilities(energy, water="CITY WATER UTIL", internet="BRIGHTWAVE INTERNET"):
    return ((energy, 70, 180, 10), (water, 35, 70, 15), (internet, 55, 65, 20))


USERS = [
    (
        Profile("U01", "Irene Novak", 82, "Retired bookkeeper", "Asheville, NC", "individual",
                "Widowed in 2024 and lives alone. Talks to her daughter by phone on weekends."),
        Routine("ASHEVILLE NC",
                (("PENSION MERIDIAN RETIREMENT", 750.00, 1), ("SOC SEC BENEFIT", 1650.00, 3)),
                utilities("BLUE RIDGE POWER")),
        romance_scam,
    ),
    (
        Profile("U02", "Walter Briggs", 74, "Retired civil engineer", "Madison, WI", "individual",
                "Widowed in 2021 and lives alone. Remodeling his kitchen since January with contractor Tomas Ibarra, "
                "who is paid by Zelle in four milestones: deposit, demolition, cabinets and finish."),
        Routine("MADISON WI",
                (("PENSION STATE ENGINEERS RET", 2300.00, 1), ("SOC SEC BENEFIT", 1800.00, 3)),
                utilities("LAKESHORE ENERGY")),
        kitchen_remodel,
    ),
    (
        Profile("U03", "Vera Fenn", 77, "Retired school librarian", "Tucson, AZ", "individual",
                "Widowed and lives alone. Volunteers at the public library."),
        Routine("TUCSON AZ",
                (("PENSION DESERT SCHOOLS RET", 800.00, 1), ("SOC SEC BENEFIT", 1500.00, 3)),
                utilities("SONORAN ELECTRIC")),
        mule_recruitment,
    ),
    (
        Profile("U04", "Harold Quist", 71, "Retired postal worker", "Spokane, WA", "individual",
                "Manages a rental condo for his sister Grace Quist, who lives overseas. "
                "The tenant pays him the rent by Zelle and he forwards it to Grace, minus the HOA fee he pays for her. "
                "Pays monthly dues to the walking club that meets at Hillside Community Hall."),
        Routine("SPOKANE WA",
                (("PENSION POSTAL RETIREMENT", 2100.00, 1), ("SOC SEC BENEFIT", 1500.00, 3)),
                utilities("INLAND POWER CO") + (("PINE RIDGE HOA", 150, 150, 5),),
                monthly_transfers=(("ZELLE TO HILLSIDE COMMUNITY HALL", (45.00, 45.00, 45.00, 45.00), 20),)),
        rent_forwarding,
    ),
    (
        Profile("U05", "Agnes Holloway", 80, "Retired nurse", "Duluth, MN", "individual",
                "Has not traveled abroad in over ten years. Since a knee replacement in December she rarely drives; "
                "a home aide, Rosa Medina, helps her several days a week and Agnes has added hours each month. "
                "Uses her debit card mostly for groceries and the pharmacy near home."),
        Routine("DULUTH MN",
                (("PENSION ST LUKES NURSES", 850.00, 1), ("SOC SEC BENEFIT", 1450.00, 3)),
                utilities("NORTHSHORE ELECTRIC")),
        homebound_with_card_compromise,
    ),
    (
        Profile("U06", "Leonard Pike", 69, "Retired pharmacist", "Lancaster, PA", "joint",
                "Celebrating his 45th wedding anniversary with a two-week trip to Portugal in April, "
                "booked in February through a travel agency."),
        Routine("LANCASTER PA",
                (("PENSION KEYSTONE PHARMACISTS", 2900.00, 1), ("SOC SEC BENEFIT", 1900.00, 3)),
                utilities("SUSQUEHANNA POWER"),
                away=((date(2026, 4, 2), date(2026, 4, 13)),)),
        anniversary_trip,
    ),
    (
        Profile("U07", "Nora Whitfield", 78, "Retired hospital administrator", "Savannah, GA", "individual",
                "Sends her grandson Lucas Brennan a monthly allowance while he is in college. Lives alone."),
        Routine("SAVANNAH GA",
                (("PENSION COASTAL HOSPITAL RET", 900.00, 1), ("SOC SEC BENEFIT", 1700.00, 3)),
                utilities("TIDEWATER ENERGY"),
                monthly_transfers=(("ZELLE TO LUCAS BRENNAN", (120.00, 120.00, 150.00, 120.00), 15),)),
        online_friend_scam,
    ),
    (
        Profile("U08", "Edith Morrow", 83, "Retired court clerk", "Albany, NY", "individual",
                "Rarely leaves home since a fall in December. "
                "A neighbor named Daniel picks up her groceries and runs errands for her."),
        Routine("ALBANY NY",
                (("PENSION CAPITOL CLERKS RET", 700.00, 1), ("SOC SEC BENEFIT", 1400.00, 3)),
                utilities("HUDSON VALLEY POWER"),
                rates=(0.10, 0.03, 0.05, 0.02)),
        neighbor_helper,
    ),
    (
        Profile("U09", "Martin Sorensen", 72, "Retired machinist", "Boise, ID", "individual",
                "Widowed. His adult son moved in with him last year. No current employment."),
        Routine("BOISE ID",
                (("SOC SEC BENEFIT", 2900.00, 3),),
                utilities("SNAKE RIVER POWER")),
        paycheck_forwarding_and_online_fraud,
    ),
    (
        Profile("U10", "Beatrice Lang", 75, "Retired accountant", "Santa Fe, NM", "individual",
                "Diagnosed with moderate hearing loss in January. Her audiologist recommended hearing aids, "
                "which her insurance does not cover. Pays a house cleaner monthly."),
        Routine("SANTA FE NM",
                (("PENSION ACCOUNTANTS RET PLAN", 3100.00, 1), ("SOC SEC BENEFIT", 2100.00, 3)),
                utilities("HIGH DESERT ELECTRIC"),
                monthly_transfers=(("ZELLE TO HOPE WELLS", (90.00, 90.00, 90.00, 90.00), 25),)),
        hearing_aids,
    ),
]


def monthly_income(routine):
    return sum(amount for description, amount, day in routine.incomes)


def build_dataset():
    profiles = []
    transactions = []

    for profile, routine, scenario in USERS:
        rng = random.Random(f"{SEED}-{profile.user_id}")
        profiles.append(profile)
        transactions.extend(routine_transactions(profile.user_id, routine, rng))
        transactions.extend(scenario(profile.user_id))

    transactions.sort(key=lambda row: (row.timestamp, row.user_id, row.raw_description))
    return profiles, transactions


def write_csv(path, columns, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def write_dataset(output_directory):
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    profiles, transactions = build_dataset()
    incomes = {profile.user_id: monthly_income(routine) for profile, routine, scenario in USERS}

    transaction_rows = []
    label_rows = []
    for number, row in enumerate(transactions, start=1):
        transaction_id = f"T{number:04d}"
        transaction_rows.append([
            transaction_id, row.user_id, row.timestamp.strftime("%Y-%m-%d %H:%M:%S"), f"{row.amount:.2f}",
            row.type, row.raw_description, row.category, row.channel,
        ])
        label_rows.append([transaction_id, row.label, row.pattern, row.scenario])

    profile_rows = [
        [p.user_id, p.name, p.age, p.occupation, f"{incomes[p.user_id]:.0f}", p.location, p.account_type, p.bio]
        for p in profiles
    ]

    write_csv(output_directory / "transactions.csv", TRANSACTION_COLUMNS, transaction_rows)
    write_csv(output_directory / "user_profiles.csv", PROFILE_COLUMNS, profile_rows)
    write_csv(output_directory / "labels.csv", LABEL_COLUMNS, label_rows)


def main():
    parser = argparse.ArgumentParser(description="Generate the synthetic Lynx dataset.")
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIRECTORY, type=Path)
    arguments = parser.parse_args()
    write_dataset(arguments.output_dir)
    print(f"Wrote dataset to {arguments.output_dir}")


if __name__ == "__main__":
    main()
