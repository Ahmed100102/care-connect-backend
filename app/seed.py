from sqlalchemy.orm import Session
from app.models import User, NurseProfile, NurseService, ServiceCategory, Address, ServiceRequest, Conversation, Message, Review, Notification
from app.auth import hash_password
from datetime import datetime, timezone, timedelta


def run_seed(db: Session):
    # --- Categories ---
    cats_data = [
        dict(name="Wound Care", icon="🩹", description="Dressing changes, wound monitoring, post-surgical care", order=1),
        dict(name="Medication Management", icon="💊", description="IV therapy, injections, medication administration", order=2),
        dict(name="Physical Therapy", icon="🏃", description="Mobility exercises, rehabilitation, strength training", order=3),
        dict(name="Elderly Care", icon="👴", description="Companionship, daily living assistance, fall prevention", order=4),
        dict(name="Post-Operative Care", icon="🏥", description="Recovery monitoring, pain management, follow-up", order=5),
        dict(name="Pediatric Care", icon="👶", description="Child health monitoring, vaccination support", order=6),
        dict(name="Chronic Disease", icon="❤️", description="Diabetes, hypertension, cardiac care management", order=7),
        dict(name="Mental Health Support", icon="🧠", description="Emotional support, routine structure, medication compliance", order=8),
    ]
    cat_ids = {}
    for c in cats_data:
        existing = db.query(ServiceCategory).filter(ServiceCategory.name == c["name"]).first()
        if not existing:
            obj = ServiceCategory(**c)
            db.add(obj)
            db.flush()
            cat_ids[c["name"]] = obj.id
        else:
            cat_ids[c["name"]] = existing.id

    # --- Admin ---
    if not db.query(User).filter(User.email == "admin@test.com").first():
        db.add(User(email="admin@test.com", password=hash_password("password123"), name="Admin User", role="admin", phone="+216 71 000 001"))

    # --- Customer ---
    customer = db.query(User).filter(User.email == "customer@test.com").first()
    if not customer:
        customer = User(email="customer@test.com", password=hash_password("password123"), name="Sara Ben Ali", role="customer", phone="+216 22 100 200")
        db.add(customer)
        db.flush()

    addr = db.query(Address).filter(Address.userId == customer.id).first()
    if not addr:
        addr = Address(userId=customer.id, label="Domicile", street="12 Avenue Habib Bourguiba", city="Tunis", lat=36.8190, lng=10.1658, isDefault=True)
        db.add(addr)
        db.flush()

    # --- Nurse 1: Tunis ---
    nurse1_user = db.query(User).filter(User.email == "nurse@test.com").first()
    if not nurse1_user:
        nurse1_user = User(email="nurse@test.com", password=hash_password("password123"), name="Amina Trabelsi", role="nurse", phone="+216 22 345 678")
        db.add(nurse1_user)
        db.flush()

    nurse1_profile = db.query(NurseProfile).filter(NurseProfile.userId == nurse1_user.id).first()
    if not nurse1_profile:
        import json
        nurse1_profile = NurseProfile(
            userId=nurse1_user.id,
            bio="Infirmière diplômée avec 8 ans d'expérience en soins de plaies et suivi post-opératoire. Je fournis des soins professionnels et bienveillants à domicile, à Tunis et ses environs.",
            licenseNumber="RN-TUN-20156",
            yearsExperience=8,
            languages="Arabe, Français, Anglais",
            verifyStatus="approved",
            availStatus="available",
            serviceCity="Tunis",
            isActive=True,
            serviceAreaJson=json.dumps({"lat": 36.8190, "lng": 10.1658, "radiusKm": 15}),
            workingHours=json.dumps({"mon": "08:00-18:00", "tue": "08:00-18:00", "wed": "08:00-18:00", "thu": "08:00-18:00", "fri": "off", "sat": "09:00-14:00", "sun": "off"}),
        )
        db.add(nurse1_profile)
        db.flush()

        db.add(NurseService(nurseProfileId=nurse1_profile.id, categoryId=cat_ids["Wound Care"],
            title="Pansements et soins de plaies", description="Nettoyage et pansement professionnel des plaies post-opératoires et chroniques.",
            priceMode="negotiable", priceFrom=40, priceTo=120, durationMin=60))
        db.add(NurseService(nurseProfileId=nurse1_profile.id, categoryId=cat_ids["Post-Operative Care"],
            title="Suivi post-opératoire", description="Surveillance de la récupération après chirurgie, gestion de la douleur et bilans de santé.",
            priceMode="negotiable", priceFrom=80, priceTo=200, durationMin=120))
        db.flush()

    # --- Nurse 2: Sfax ---
    nurse2_user = db.query(User).filter(User.email == "nurse2@test.com").first()
    if not nurse2_user:
        nurse2_user = User(email="nurse2@test.com", password=hash_password("password123"), name="Karim Sfaxi", role="nurse", phone="+216 25 678 901")
        db.add(nurse2_user)
        db.flush()

    nurse2_profile = db.query(NurseProfile).filter(NurseProfile.userId == nurse2_user.id).first()
    if not nurse2_profile:
        import json
        nurse2_profile = NurseProfile(
            userId=nurse2_user.id,
            bio="Infirmier spécialisé en soins aux personnes âgées et gestion des maladies chroniques. 12 ans d'expérience à Sfax. Je m'engage à améliorer la qualité de vie de mes patients.",
            licenseNumber="RN-TUN-20789",
            yearsExperience=12,
            languages="Arabe, Français",
            verifyStatus="approved",
            availStatus="available",
            serviceCity="Sfax",
            isActive=True,
            serviceAreaJson=json.dumps({"lat": 34.7406, "lng": 10.7603, "radiusKm": 20}),
            workingHours=json.dumps({"mon": "07:00-17:00", "tue": "07:00-17:00", "wed": "07:00-17:00", "thu": "07:00-17:00", "fri": "off", "sat": "08:00-13:00", "sun": "off"}),
        )
        db.add(nurse2_profile)
        db.flush()

        db.add(NurseService(nurseProfileId=nurse2_profile.id, categoryId=cat_ids["Elderly Care"],
            title="Soins aux personnes âgées", description="Assistance quotidienne et suivi de santé pour les seniors à domicile.",
            priceMode="negotiable", priceFrom=35, priceTo=100, durationMin=180))
        db.add(NurseService(nurseProfileId=nurse2_profile.id, categoryId=cat_ids["Chronic Disease"],
            title="Gestion du diabète et maladies chroniques", description="Surveillance de la glycémie, soins du pied diabétique et éducation thérapeutique.",
            priceMode="negotiable", priceFrom=60, priceTo=150, durationMin=90))
        db.flush()

    # --- Nurse 3: Sousse (pending) ---
    nurse3_user = db.query(User).filter(User.email == "nurse3@test.com").first()
    if not nurse3_user:
        nurse3_user = User(email="nurse3@test.com", password=hash_password("password123"), name="Fatima Zahra Mejri", role="nurse", phone="+216 98 234 567")
        db.add(nurse3_user)
        db.flush()

        db.add(NurseProfile(
            userId=nurse3_user.id,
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

    # --- Sample Request + Conversation ---
    existing_req = db.query(ServiceRequest).filter(ServiceRequest.customerId == customer.id).first()
    if not existing_req and nurse1_profile:
        req = ServiceRequest(
            customerId=customer.id,
            nurseProfileId=nurse1_profile.id,
            categoryId=cat_ids["Wound Care"],
            addressId=addr.id,
            type="listed",
            mode="direct",
            title="Changement de pansement hebdomadaire",
            description="J'ai eu une opération du genou et j'ai besoin de soins de plaies professionnels deux fois par semaine.",
            desiredDate=datetime.now(timezone.utc) + timedelta(days=2),
            status="accepted",
            agreedPrice=90,
            patientNotes="Patient de 45 ans, aucune allergie connue.",
        )
        db.add(req)
        db.flush()

        conv = Conversation(requestId=req.id, nurseProfileId=nurse1_profile.id, lastMessageAt=datetime.now(timezone.utc))
        db.add(conv)
        db.flush()

        db.add(Message(conversationId=conv.id, senderId=customer.id, content="Bonjour ! J'ai besoin d'aide pour les soins de plaie après mon opération du genou.", isRead=True))
        db.add(Message(conversationId=conv.id, senderId=nurse1_user.id, content="Bonjour Sara ! Oui, je suis spécialisée dans les soins post-opératoires. Je peux venir deux fois par semaine.", isRead=True))
        db.add(Message(conversationId=conv.id, senderId=nurse1_user.id, content="Je propose 90 TND par visite, matériel inclus.", type="offer", offerAmount=90, isRead=True))
        db.add(Message(conversationId=conv.id, senderId=customer.id, content="Ça me convient. On commence jeudi ?", isRead=False))

        db.add(Notification(userId=customer.id, type="request_accepted", title="Demande acceptée", body="Amina Trabelsi a accepté votre demande de soins de plaies.", link=f"/customer/requests/{req.id}"))
        db.add(Notification(userId=nurse1_user.id, type="new_request", title="Nouvelle demande de service", body="Vous avez une nouvelle demande de soins de plaies de Sara Ben Ali.", isRead=True))
        db.flush()

    db.commit()


if __name__ == "__main__":
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        run_seed(db)
        print("✓ Database seeded successfully")
        print("\n--- Demo Credentials ---")
        print("Customer : customer@test.com / password123")
        print("Nurse    : nurse@test.com    / password123")
        print("Admin    : admin@test.com    / password123")
    finally:
        db.close()
