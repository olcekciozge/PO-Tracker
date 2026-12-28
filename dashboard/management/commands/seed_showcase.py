"""Sunum için dolu demo verisi: python manage.py seed_showcase

Önce seed_demo'yu çalıştırır (Elif örneği olduğu gibi kalır), sonra bir bölümü
dolduracak kadar öğretim üyesi, öğrenci, ders, LO, ağırlık ve not ekler.
Tekrar çalıştırmak güvenlidir: var olan kayıtlar ve elle değiştirilen notlar korunur.
"""
import hashlib

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from courses.models import Assessment, Course, Enrollment
from grades.models import Grade
from outcomes.models import LOPO, AssessmentLO, LearningOutcome, ProgramOutcome

from .seed_demo import demo_user

TERM = "Güz 2026"

INSTRUCTORS = [
    ("ayse.kaya", "Ayşe", "Kaya"),
    ("mehmet.ozturk", "Mehmet", "Öztürk"),
    ("zeynep.arslan", "Zeynep", "Arslan"),
]

# (kullanıcı adı, ad, soyad, öğrenci no, genel başarı 0–100)
STUDENTS = [
    ("ahmet.celik", "Ahmet", "Çelik", "2022011", 84),
    ("selin.aydin", "Selin", "Aydın", "2022014", 91),
    ("emre.sahin", "Emre", "Şahin", "2022019", 68),
    ("deniz.koc", "Deniz", "Koç", "2022023", 77),
    ("burak.yildiz", "Burak", "Yıldız", "2023005", 73),
    ("ece.dogan", "Ece", "Doğan", "2023008", 88),
    ("mert.aksoy", "Mert", "Aksoy", "2023011", 61),
    ("irem.polat", "İrem", "Polat", "2023013", 82),
    ("kaan.erdem", "Kaan", "Erdem", "2023017", 70),
    ("zehra.kurt", "Zehra", "Kurt", "2023021", 94),
    ("onur.tas", "Onur", "Taş", "2023024", 57),
    ("melis.ozkan", "Melis", "Özkan", "2023026", 79),
    ("yusuf.aslan", "Yusuf", "Aslan", "2024003", 75),
    ("ayla.cetin", "Ayla", "Çetin", "2024006", 86),
    ("berk.gunes", "Berk", "Güneş", "2024009", 64),
    ("nehir.bulut", "Nehir", "Bulut", "2024012", 90),
    ("arda.keskin", "Arda", "Keskin", "2024015", 71),
    ("su.altin", "Su", "Altın", "2024018", 80),
]

# Her ders: kod, ad, dersi veren, kayıtlı öğrenciler (öğrenci no ön eki),
# değerlendirmeler (ad, ağırlık, not girildi mi), LO'lar,
# değerlendirme→LO ağırlıkları (%), LO→PO ağırlıkları (1–5).
COURSES = [
    {
        "code": "CSE 321", "title": "Data Systems", "teacher": "ayse.kaya",
        "students": ("2023", "can"),
        "assessments": [("Ara Sınav", 30, True), ("Ödevler", 20, True), ("Dönem Projesi", 50, True)],
        "los": [
            ("LO1", "İlişkisel veri modeli tasarlama ve normalize etme"),
            ("LO2", "SQL ile sorgu yazma ve sorgu performansını iyileştirme"),
            ("LO3", "Transaction, tutarlılık ve ölçeklenebilirlik kavramlarını uygulama"),
        ],
        "assessment_lo": [
            ("Ara Sınav", "LO1", 50), ("Ara Sınav", "LO2", 50),
            ("Ödevler", "LO2", 100),
            ("Dönem Projesi", "LO1", 30), ("Dönem Projesi", "LO3", 100),
        ],
        "lo_po": [("LO1", 1, 4), ("LO1", 3, 3), ("LO2", 2, 5), ("LO2", 4, 3), ("LO3", 3, 4), ("LO3", 5, 3)],
    },
    {
        "code": "CSE 101", "title": "Programlamaya Giriş", "teacher": "mehmet.ozturk",
        "students": ("2024",),
        "assessments": [("Quiz", 20, True), ("Ara Sınav", 30, True), ("Final", 50, True)],
        "los": [
            ("LO1", "Temel programlama yapılarını (koşul, döngü, fonksiyon) kullanma"),
            ("LO2", "Bir problemi algoritmaya dönüştürüp kodlama"),
            ("LO3", "Kodu test etme ve hatalarını ayıklama"),
        ],
        "assessment_lo": [
            ("Quiz", "LO1", 100), ("Ara Sınav", "LO1", 50), ("Ara Sınav", "LO2", 50),
            ("Final", "LO2", 60), ("Final", "LO3", 40),
        ],
        "lo_po": [("LO1", 1, 3), ("LO2", 2, 4), ("LO3", 4, 4), ("LO3", 8, 2)],
    },
    {
        "code": "CSE 211", "title": "Veri Yapıları", "teacher": "zeynep.arslan",
        "students": ("2024",),
        "assessments": [("Ara Sınav", 40, True), ("Laboratuvar", 20, True), ("Final", 40, False)],
        "los": [
            ("LO1", "Liste, yığın, kuyruk ve ağaç yapılarını açıklama"),
            ("LO2", "Uygun veri yapısını seçip uygulama"),
            ("LO3", "Algoritmaların zaman ve bellek karmaşıklığını analiz etme"),
        ],
        "assessment_lo": [
            ("Ara Sınav", "LO1", 60), ("Ara Sınav", "LO3", 40),
            ("Laboratuvar", "LO2", 100),
            ("Final", "LO2", 50), ("Final", "LO3", 50),
        ],
        "lo_po": [("LO1", 1, 4), ("LO2", 2, 4), ("LO2", 4, 3), ("LO3", 5, 4), ("LO3", 1, 2)],
    },
    {
        "code": "CSE 499", "title": "Bitirme Projesi", "teacher": "demo.bolum",
        "students": ("2022",),
        "assessments": [("Ara Rapor", 20, True), ("Final Raporu", 40, True), ("Sunum", 40, True)],
        "los": [
            ("LO1", "Gerçek bir problem için mühendislik çözümü tasarlama"),
            ("LO2", "Projeyi takım içinde planlama ve yürütme"),
            ("LO3", "Sonuçları yazılı ve sözlü olarak sunma"),
            ("LO4", "Çözümün etik, toplumsal ve hukuki etkilerini değerlendirme"),
        ],
        "assessment_lo": [
            ("Ara Rapor", "LO2", 60), ("Ara Rapor", "LO1", 40),
            ("Final Raporu", "LO1", 60), ("Final Raporu", "LO4", 40),
            ("Sunum", "LO3", 100), ("Sunum", "LO2", 40),
        ],
        "lo_po": [
            ("LO1", 3, 5), ("LO1", 2, 3), ("LO2", 6, 5), ("LO2", 10, 4),
            ("LO3", 7, 5), ("LO4", 9, 4), ("LO4", 11, 4), ("LO4", 8, 2),
        ],
    },
]

# CSE 311'e Elif ve Can'ın yanına 2023 girişli öğrenciler de eklenir (Elif'in örnek notları değişmez).
CSE311_GRADED = ("Ara Sınav I", "Proje")


def score_for(student, assessment_name, course_code, ability):
    """Her öğrenci ve değerlendirme için her seferinde aynı çıkan, gerçekçi bir not."""
    digest = hashlib.sha256(f"{student}|{course_code}|{assessment_name}".encode()).digest()
    spread = digest[0] % 25 - 12  # -12 … +12
    return max(35, min(100, ability + spread))


class Command(BaseCommand):
    help = "Sunum için dolu demo verisi oluşturur (önce seed_demo'yu çalıştırır; tekrar çalıştırmak güvenlidir)."

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("seed_demo", stdout=self.stdout)

        pos = {int(po.code[2:]): po for po in ProgramOutcome.objects.filter(code__startswith="PO")}
        teachers = {"demo.bolum": User.objects.get(username="demo.bolum")}
        for username, first, last in INSTRUCTORS:
            teachers[username] = demo_user(username, first, last, User.Role.INSTRUCTOR, department_code="CSE")

        abilities = {"can": 90}
        students = {"can": User.objects.get(username="can")}
        for username, first, last, number, ability in STUDENTS:
            students[username] = demo_user(username, first, last, User.Role.STUDENT, number, department_code="CSE")
            abilities[username] = ability

        def grade(student_key, assessment, course_code):
            Grade.objects.get_or_create(
                student=students[student_key], assessment=assessment,
                defaults={"score": score_for(student_key, assessment.name, course_code, abilities[student_key])},
            )

        # CSE 311: 2023 girişliler de derse katılır.
        cse311 = Course.objects.get(code="CSE 311", term=TERM)
        for key, user in students.items():
            if key != "can" and user.student_number.startswith("2023"):
                Enrollment.objects.get_or_create(student=user, course=cse311)
                for name in CSE311_GRADED:
                    grade(key, Assessment.objects.get(course=cse311, name=name), "CSE 311")

        for spec in COURSES:
            course, _ = Course.objects.get_or_create(
                code=spec["code"], term=TERM,
                defaults={"title": spec["title"], "instructor": teachers[spec["teacher"]]},
            )
            assessments = {}
            for name, weight, _graded in spec["assessments"]:
                assessments[name], _ = Assessment.objects.get_or_create(
                    course=course, name=name, defaults={"weight": weight}
                )
            los = {}
            for code, description in spec["los"]:
                los[code], _ = LearningOutcome.objects.get_or_create(
                    course=course, code=code, defaults={"description": description}
                )
            for name, lo, weight in spec["assessment_lo"]:
                AssessmentLO.objects.get_or_create(
                    assessment=assessments[name], lo=los[lo], defaults={"weight": weight}
                )
            for lo, po, weight in spec["lo_po"]:
                LOPO.objects.get_or_create(lo=los[lo], po=pos[po], defaults={"weight": weight})

            for key, user in students.items():
                if key in spec["students"] or user.student_number[:4] in spec["students"]:
                    Enrollment.objects.get_or_create(student=user, course=course)
                    for name, _weight, graded in spec["assessments"]:
                        if graded:
                            grade(key, assessments[name], spec["code"])

        self.stdout.write(self.style.SUCCESS(
            f"Sunum verisi hazır: {User.objects.filter(role=User.Role.STUDENT).count()} öğrenci, "
            f"{Course.objects.count()} ders, {Grade.objects.count()} not."
        ))