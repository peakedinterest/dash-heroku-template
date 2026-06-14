"""One-off demo data seeder for screenshots."""
import random
from datetime import datetime, timedelta

from app import server
from db import db
from models import Area, Attachment, Incident, Site, User
from services.storage import get_storage

random.seed(7)

TITLES = {
    "theft": ["Laptop stolen from desk", "Tools missing from van", "Cash drawer shortage",
              "Bike taken from rack", "Copper wire theft"],
    "trespassing": ["Intruder in parking lot", "After-hours entry attempt",
                    "Unknown person on roof", "Fence breach detected"],
    "vandalism": ["Graffiti on east wall", "Smashed window lobby", "Slashed tires fleet",
                  "Damaged security camera"],
    "access_violation": ["Tailgating at main gate", "Badge shared between staff",
                         "Door propped open overnight", "Unauthorized server room entry"],
    "other": ["Suspicious package reported", "Fire door alarm triggered"],
}
SEVERITIES = ["low", "medium", "high", "critical"]
STATUSES = ["open", "investigating", "closed"]

with server.app_context():
    db.drop_all()
    db.create_all()

    # Sites + areas
    hq = Site(name="Downtown HQ", address="100 Market St", city="Metropolis", region="CA")
    wh = Site(name="North Warehouse", address="42 Industrial Rd", city="Rivertown", region="CA")
    rt = Site(name="Riverside Retail", address="7 Riverside Ave", city="Rivertown", region="CA")
    for s, areas in [(hq, ["Lobby", "Parking Garage", "Server Room"]),
                     (wh, ["Loading Dock", "Storage Bay A", "Yard"]),
                     (rt, ["Sales Floor", "Stock Room"])]:
        s.areas = [Area(name=a) for a in areas]
        db.session.add(s)
    db.session.flush()

    # Users
    admin = User(username="admin", email="admin@example.com", role="admin")
    admin.set_password("demo")
    admin.sites = [hq, wh, rt]

    sam = User(username="sam.reyes", email="sam@example.com", role="reporter")
    sam.set_password("demo"); sam.sites = [hq]
    jo = User(username="jordan.lee", email="jordan@example.com", role="reporter")
    jo.set_password("demo"); jo.sites = [wh, rt]
    db.session.add_all([admin, sam, jo])
    db.session.flush()

    reporters_by_site = {hq.id: [sam, admin], wh.id: [jo, admin], rt.id: [jo, admin]}
    all_sites = [hq, wh, rt]

    now = datetime(2026, 6, 14, 12, 0)
    count = 0
    for i in range(38):
        site = random.choice(all_sites)
        category = random.choice(list(TITLES.keys()))
        area = random.choice(site.areas) if site.areas else None
        reporter = random.choice(reporters_by_site[site.id])
        occurred = now - timedelta(days=random.randint(0, 80),
                                   hours=random.randint(0, 23))
        inc = Incident(
            title=random.choice(TITLES[category]),
            description=("Reported during routine patrol. Details captured on site; "
                         "follow-up assigned to security lead."),
            occurred_at=occurred,
            site_id=site.id,
            area_id=area.id if area else None,
            location_detail=random.choice(["Near entrance", "Rear exit", "Aisle 4",
                                            "Loading ramp", ""]),
            category=category,
            severity=random.choices(SEVERITIES, weights=[4, 5, 3, 1])[0],
            status=random.choices(STATUSES, weights=[4, 2, 4])[0],
            involved_persons=random.choice(["Unknown", "Contractor (badge #4471)",
                                            "Former employee", ""]),
            witnesses=random.choice(["Front desk staff", "Night guard", ""]),
            reporter_id=reporter.id,
        )
        db.session.add(inc)
        count += 1
    db.session.commit()

    # Attach a sample image to the first incident so the detail page shows an attachment.
    first = Incident.query.order_by(Incident.id).first()
    png = bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4"
        "890000000a49444154789c6360000002000154a24f6f0000000049454e44ae426082"
    )
    key = get_storage().save(png, "evidence.png")
    db.session.add(Attachment(incident_id=first.id, filename="evidence.png",
                              storage_key=key, size_bytes=len(png),
                              uploaded_by=admin.id))
    db.session.commit()

    print(f"Seeded {count} incidents across 3 sites. "
          f"admin/demo, sam.reyes/demo, jordan.lee/demo")
