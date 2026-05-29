"""
Reset Algerian nurse records and reseed with Tunisian nurses.
Run from /home/ubuntu/care-connect/care-connect-backend:
    python reset_nurses.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from app.database import SessionLocal
from app.models import (
    User, NurseProfile, NurseService,
    ServiceRequest, Conversation, Message, Review, Notification
)
import json

ALGERIAN_EMAILS = ["nurse@test.com", "nurse2@test.com", "nurse3@test.com"]

db = SessionLocal()
try:
    # ------------------------------------------------------------------ #
    # 1. Collect user IDs to delete
    # ------------------------------------------------------------------ #
    users_to_delete = db.query(User).filter(User.email.in_(ALGERIAN_EMAILS)).all()
    user_ids = [u.id for u in users_to_delete]
    print(f"Found {len(user_ids)} nurse user(s) to delete: {[u.email for u in users_to_delete]}")

    for uid in user_ids:
        profile = db.query(NurseProfile).filter(NurseProfile.userId == uid).first()
        if profile:
            pid = profile.id

            # Delete conversations + messages tied to this nurse's requests
            convs = db.query(Conversation).filter(Conversation.nurseProfileId == pid).all()
            for conv in convs:
                db.query(Message).filter(Message.conversationId == conv.id).delete()
                db.delete(conv)

            # Delete service requests where this nurse is involved
            db.query(ServiceRequest).filter(ServiceRequest.nurseProfileId == pid).delete()

            # Delete nurse services
            db.query(NurseService).filter(NurseService.nurseProfileId == pid).delete()

            # Delete reviews referencing this nurse profile
            if hasattr(Review, 'nurseProfileId'):
                db.query(Review).filter(Review.nurseProfileId == pid).delete()

            db.delete(profile)

        # Delete notifications for this user
        db.query(Notification).filter(Notification.userId == uid).delete()
        db.delete(db.query(User).filter(User.id == uid).first())

    db.flush()
    print("Old Algerian nurses deleted.")

    # ------------------------------------------------------------------ #
    # 2. Re-seed Tunisian nurses
    # ------------------------------------------------------------------ #
    from app.auth import hash_password
    from app.models import ServiceCategory

    cat_ids = {c.name: c.id for c in db.query(ServiceCategory).all()}

    # ---- Nurse 1: Tunis ----
    n1 = User(
        email="nurse@test.com",
        password=hash_password("password123"),
        name="Amina Trabelsi",
        role="nurse",
        phone="+216 22 345 678",
    )
    db.add(n1)
    db.flush()

    p1 = NurseProfile(
        userId=n1.id,
        bio="Infirmière diplômée avec 8 ans d'expérience en soins de plaies et suivi post-opératoire. Je fournis des soins professionnels et bienveillants à domicile, à Tunis et ses environs.",
        licenseNumber="RN-TUN-20156",
        yearsExperience=8,
        languages="Arabe, Français, Anglais",
        verifyStatus="approved",
        availStatus="available",
        serviceCity="Tunis",
        isActive=True,
        serviceAreaJson=json.dumps({"lat": 36.8190, "lng": 10.1658, "radiusKm": 15}),
        workingHours=json.dumps({
            "mon": "08:00-18:00", "tue": "08:00-18:00",
            "wed": "08:00-18:00", "thu": "08:00-18:00",
            "fri": "off", "sat": "09:00-14:00", "sun": "off"
        }),
    )
    db.add(p1)
    db.flush()

    if "Wound Care" in cat_ids:
        db.add(NurseService(
            nurseProfileId=p1.id, categoryId=cat_ids["Wound Care"],
            title="Pansements et soins de plaies",
            description="Nettoyage et pansement professionnel des plaies post-opératoires et chroniques.",
            priceMode="negotiable", priceFrom=40, priceTo=120, durationMin=60,
        ))
    if "Post-Operative Care" in cat_ids:
        db.add(NurseService(
            nurseProfileId=p1.id, categoryId=cat_ids["Post-Operative Care"],
            title="Suivi post-opératoire",
            description="Surveillance de la récupération après chirurgie, gestion de la douleur et bilans de santé.",
            priceMode="negotiable", priceFrom=80, priceTo=200, durationMin=120,
        ))
    db.flush()

    # ---- Nurse 2: Sfax ----
    n2 = User(
        email="nurse2@test.com",
        password=hash_password("password123"),
        name="Karim Sfaxi",
        role="nurse",
        phone="+216 25 678 901",
    )
    db.add(n2)
    db.flush()

    p2 = NurseProfile(
        userId=n2.id,
        bio="Infirmier spécialisé en soins aux personnes âgées et gestion des maladies chroniques. 12 ans d'expérience à Sfax. Je m'engage à améliorer la qualité de vie de mes patients.",
        licenseNumber="RN-TUN-20789",
        yearsExperience=12,
        languages="Arabe, Français",
        verifyStatus="approved",
        availStatus="available",
        serviceCity="Sfax",
        isActive=True,
        serviceAreaJson=json.dumps({"lat": 34.7406, "lng": 10.7603, "radiusKm": 20}),
        workingHours=json.dumps({
            "mon": "07:00-17:00", "tue": "07:00-17:00",
            "wed": "07:00-17:00", "thu": "07:00-17:00",
            "fri": "off", "sat": "08:00-13:00", "sun": "off"
        }),
    )
    db.add(p2)
    db.flush()

    if "Elderly Care" in cat_ids:
        db.add(NurseService(
            nurseProfileId=p2.id, categoryId=cat_ids["Elderly Care"],
            title="Soins aux personnes âgées",
            description="Assistance quotidienne et suivi de santé pour les seniors à domicile.",
            priceMode="negotiable", priceFrom=35, priceTo=100, durationMin=180,
        ))
    if "Chronic Disease" in cat_ids:
        db.add(NurseService(
            nurseProfileId=p2.id, categoryId=cat_ids["Chronic Disease"],
            title="Gestion du diabète et maladies chroniques",
            description="Surveillance de la glycémie, soins du pied diabétique et éducation thérapeutique.",
            priceMode="negotiable", priceFrom=60, priceTo=150, durationMin=90,
        ))
    db.flush()

    # ---- Nurse 3: Sousse (pending verification) ----
    n3 = User(
        email="nurse3@test.com",
        password=hash_password("password123"),
        name="Fatima Zahra Mejri",
        role="nurse",
        phone="+216 98 234 567",
    )
    db.add(n3)
    db.flush()

    db.add(NurseProfile(
        userId=n3.id,
        bio="Infirmière pédiatrique avec 5 ans d'expérience à Sousse. Passionnée par la santé de l'enfant.",
        licenseNumber="RN-TUN-20943",
        yearsExperience=5,
        languages="Arabe, Français",
        verifyStatus="pending",
        availStatus="offline",
        serviceCity="Sousse",
        isActive=False,
        serviceAreaJson=json.dumps({"lat": 35.8245, "lng": 10.6346, "radiusKm": 10}),
    ))
    db.flush()

    db.commit()
    print("✓ Tunisian nurses seeded successfully.")
    print("\n--- Nurse Accounts ---")
    print("nurse@test.com   → Amina Trabelsi   (Tunis,  approved)")
    print("nurse2@test.com  → Karim Sfaxi       (Sfax,   approved)")
    print("nurse3@test.com  → Fatima Zahra Mejri (Sousse, pending)")

finally:
    db.close()
