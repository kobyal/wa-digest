"""Build a fictional wa.db (same schema as the reader) so the whole pipeline can run without a phone.

Every group, person and message here is made up.
Usage: python3 digest/fake_data.py demo/wa.db [--lang en]   (Hebrew by default; pair --lang en with demo/categories_en.json)
"""
import os
import random
import sqlite3
import sys
import time
import zlib

G = "@g.us"
P = "@s.whatsapp.net"
CHATS = {
    "120363000000000101" + G: "הורים גן החרציות 🌼",
    "120363000000000102" + G: "הורים כיתה ב׳2",
    "120363000000000103" + G: "הבית שלנו 🏠",
    "120363000000000104" + G: "משפחה מורחבת",
    "972500000001" + P: "דנה 💛",
    "120363000000000201" + G: "ועד בית הרימון 12",
    "120363000000000202" + G: "שכונת הכרמים",
    "120363000000000301" + G: "AI Builders IL",
    "120363000000000302" + G: "רצים בפארק 🏃",
    "120363000000000303" + G: "Home Lab IL",
    "120363000000000401" + G: "Acme · platform-team",
    "120363000000000402" + G: "Acme · on-call",
    "120363000000000901" + G: "bot-test",
    "120363000000000999" + G: "ועד הורים חוג כדורגל",
}

# (hours ago, chat key, sender ("me" = the phone's owner), text)
SCRIPT = [
    (40, "120363000000000102", "מיכל", "ערב טוב הורים! ביום שישי חוגגים את ילדי דצמבר בכיתה 🎂"),
    (39.9, "120363000000000102", "מיכל", "מי שהילד שלו חוגג מתבקש להביא מגש פירות חתוכים (בינוני) עד 08:00. תודה!"),
    (39.5, "120363000000000102", "אורית", "👍"),
    (39.4, "120363000000000102", "יעל", "יש רשימה מי מביא מה?"),
    (39.3, "120363000000000102", "מיכל", "פירות מהחוגגים, שתייה מהוועד. רשימה מצורפת https://example.com/class-b2-list"),
    (38, "120363000000000101", "גננת רותי", "בוקר טוב 🌼 ביום חמישי יום פיג׳מות בגן! אפשר לבוא בפיג׳מה ולהביא בובה אהובה"),
    (37.8, "120363000000000101", "שירן", "איזה כיף 😍"),
    (37.7, "120363000000000101", "נועה", "🥰🥰"),
    (30, "120363000000000101", "גננת רותי", "תזכורת: מחר להביא חולצה לבנה לטקס חנוכה"),
    (12, "120363000000000101", "גננת רותי", "[photo] ציירנו חנוכיות היום ✨"),
    (36, "120363000000000103", "דנה", "קנית כבר חלב?"),
    (35.9, "120363000000000103", "me", "עוד לא, אקנה בדרך"),
    (20, "120363000000000103", "דנה", "אל תשכח שביום שישי מגש פירות לכיתה של נועם!! 🍉"),
    (19.8, "120363000000000103", "me", "👍"),
    (8, "972500000001", "דנה", "תתקשר אליי מהסופר בבקשה, יש עוד כמה דברים"),
    (33, "120363000000000104", "סבתא אסתר", "מי מגיע אלינו בשבת לארוחת צהריים? 🍲"),
    (32.5, "120363000000000104", "דוד אבי", "אנחנו כן, 4 אנשים"),
    (32, "120363000000000104", "סבתא אסתר", "[photo] הכנתי קובה"),
    (31.9, "120363000000000104", "מאיה", "❤️❤️❤️"),
    (28, "120363000000000201", "יוסי (ועד)", "שימו לב: ביום ראשון 09:00-13:00 תהיה הפסקת מים בבניין לצורך תיקון צנרת"),
    (27.9, "120363000000000201", "רינה", "שוב? 🙄"),
    (27.5, "120363000000000201", "יוסי (ועד)", "המעלית תקינה מאתמול. תודה על הסבלנות"),
    (26, "120363000000000202", "עיריית הכרמים", "עבודות סלילה ברחוב הגפן 27-31.12, 08:00-17:00. צפויים עיכובים"),
    (25.5, "120363000000000202", "גלעד", "מישהו מכיר אינסטלטור טוב?"),
    (25.4, "120363000000000202", "תמר", "אבי השרברב, מעולה ולא יקר. בפרטי"),
    (34, "120363000000000301", "Lior", "שאלה: מי מריץ code review עם סוכן על כל PR? איך עוצרים אותו מלהמשיך לסבב עשירי?"),
    (33.9, "120363000000000301", "Amit", "אני קובע מראש 3 סבבים ומגביל אותו רק לשינויים ב-PR. כל השאר נפתח כ-issue"),
    (33.8, "120363000000000301", "Noa", "אצלנו סוכן נפרד בודק את הבונה, והוא לא מקבל את המילה שלו. זה מה שעשה את ההבדל"),
    (33.7, "120363000000000301", "Lior", "מעניין. יש דוגמה?"),
    (33.6, "120363000000000301", "Noa", "https://example.com/builder-reviewer-pattern"),
    (22, "120363000000000301", "Dror", "יצא מודל פתוח חדש שרץ על לפטופ, מישהו ניסה? https://example.com/open-model-release"),
    (21.9, "120363000000000301", "Amit", "ניסיתי, טוב לסיכומים, פחות לקוד ארוך"),
    (10, "120363000000000301", "Admin", "מיטאפ ביום שלישי 19:00 בתל אביב: סוכנים בפרודקשן. הרשמה: https://example.com/meetup-agents"),
    (9.9, "120363000000000301", "Lior", "נרשמתי 🙌"),
    (30, "120363000000000302", "רונן", "שבת 06:30 ריצת 10 ק״מ מהכניסה הצפונית לפארק. מי בא?"),
    (29.9, "120363000000000302", "אלה", "אני! 🏃‍♀️"),
    (29.8, "120363000000000302", "me", "בא"),
    (15, "120363000000000303", "Gil", "מישהו עבר ל-Proxmox 9? שווה?"),
    (14.9, "120363000000000303", "Ben", "כן, השדרוג עבר חלק. רק לגבות קודם"),
    (18, "120363000000000401", "Shira", "@me יש PR שמחכה לך מיום שלישי: https://example.com/acme/pr/482"),
    (17.9, "120363000000000401", "Omer", "גם design review ביום ראשון 10:00, האג׳נדה בדוק"),
    (17.5, "120363000000000401", "Shira", "סיכום מהישיבה: עוברים ל-image בסיס אחד לכל השירותים. מי מתנגד שיגיד עד חמישי"),
    (6, "120363000000000402", "pager", "ALERT: disk usage 95% on build-runner-3"),
    (5.9, "120363000000000402", "Tal", "בודק"),
    (5.5, "120363000000000402", "Tal", "נוקה, היו artifacts ישנים. פתחתי טיקט להגדיל דיסק https://example.com/acme/ticket/77"),
    (4, "120363000000000901", "bot", "ping"),
    (3, "120363000000000999", "מאמן שי", "אימון ביום רביעי מוקדם ל-16:30"),
]
NOISE = ["בוקר טוב ☀️", "😂😂", "תודה!", "👍", "[sticker]", "מעולה", "❤️", "חח נכון", "אמן", "שבת שלום"]

# The same chats and messages in English (--lang en).
CHATS_EN = {
    "120363000000000101" + G: "Daisy Kindergarten parents 🌼",
    "120363000000000102" + G: "Class 2B parents",
    "120363000000000103" + G: "Our home 🏠",
    "120363000000000104" + G: "Extended family",
    "972500000001" + P: "Dana 💛",
    "120363000000000201" + G: "Rimon 12 building committee",
    "120363000000000202" + G: "Kramim neighborhood",
    "120363000000000301" + G: "AI Builders IL",
    "120363000000000302" + G: "Park runners 🏃",
    "120363000000000303" + G: "Home Lab IL",
    "120363000000000401" + G: "Acme · platform-team",
    "120363000000000402" + G: "Acme · on-call",
    "120363000000000901" + G: "bot-test",
    "120363000000000999" + G: "Kids football club parents",
}
SCRIPT_EN = [
    (40, "120363000000000102", "Michal", "Good evening parents! On Friday we celebrate the December birthdays in class 🎂"),
    (39.9, "120363000000000102", "Michal", "If your child is celebrating, please bring a platter of cut fruit (medium) by 08:00. Thanks!"),
    (39.5, "120363000000000102", "Orit", "👍"),
    (39.4, "120363000000000102", "Yael", "Is there a list of who brings what?"),
    (39.3, "120363000000000102", "Michal", "Fruit from the birthday kids, drinks from the committee. List attached https://example.com/class-b2-list"),
    (38, "120363000000000101", "Ruti (teacher)", "Good morning 🌼 Thursday is pajama day at the kindergarten! Kids can come in pajamas and bring a favorite teddy"),
    (37.8, "120363000000000101", "Shiran", "So much fun 😍"),
    (37.7, "120363000000000101", "Noa", "🥰🥰"),
    (30, "120363000000000101", "Ruti (teacher)", "Reminder: tomorrow bring a white shirt for the Hanukkah party"),
    (12, "120363000000000101", "Ruti (teacher)", "[photo] We drew menorahs today ✨"),
    (36, "120363000000000103", "Dana", "Did you buy milk yet?"),
    (35.9, "120363000000000103", "me", "Not yet, I'll get it on the way"),
    (20, "120363000000000103", "Dana", "Don't forget the fruit platter for Noam's class on Friday!! 🍉"),
    (19.8, "120363000000000103", "me", "👍"),
    (8, "972500000001", "Dana", "Call me from the supermarket please, there are a few more things"),
    (33, "120363000000000104", "Grandma Esther", "Who's coming to us for lunch on Saturday? 🍲"),
    (32.5, "120363000000000104", "Uncle Avi", "We are, 4 people"),
    (32, "120363000000000104", "Grandma Esther", "[photo] I made kubbeh"),
    (31.9, "120363000000000104", "Maya", "❤️❤️❤️"),
    (28, "120363000000000201", "Yossi (committee)", "Heads up: on Sunday 09:00-13:00 the water will be off in the building for a pipe repair"),
    (27.9, "120363000000000201", "Rina", "Again? 🙄"),
    (27.5, "120363000000000201", "Yossi (committee)", "The elevator has been working since yesterday. Thanks for your patience"),
    (26, "120363000000000202", "Kramim Municipality", "Road works on Gefen Street 27-31.12, 08:00-17:00. Expect delays"),
    (25.5, "120363000000000202", "Gilad", "Does anyone know a good plumber?"),
    (25.4, "120363000000000202", "Tamar", "Avi the plumber, excellent and not expensive. DM me"),
    (34, "120363000000000301", "Lior", "Question: who runs an agent code review on every PR? How do you stop it from going for a tenth round?"),
    (33.9, "120363000000000301", "Amit", "I fix 3 rounds up front and limit it to the changes in the PR. Everything else becomes an issue"),
    (33.8, "120363000000000301", "Noa", "We have a separate agent check the builder, and it doesn't take its word for anything. That made the difference"),
    (33.7, "120363000000000301", "Lior", "Interesting. Got an example?"),
    (33.6, "120363000000000301", "Noa", "https://example.com/builder-reviewer-pattern"),
    (22, "120363000000000301", "Dror", "A new open model that runs on a laptop just came out, anyone tried it? https://example.com/open-model-release"),
    (21.9, "120363000000000301", "Amit", "Tried it, good for summaries, less so for long code"),
    (10, "120363000000000301", "Admin", "Meetup on Tuesday 19:00 in Tel Aviv: agents in production. Sign up: https://example.com/meetup-agents"),
    (9.9, "120363000000000301", "Lior", "Signed up 🙌"),
    (30, "120363000000000302", "Ronen", "Saturday 06:30, 10 km run from the north entrance of the park. Who's in?"),
    (29.9, "120363000000000302", "Ella", "Me! 🏃‍♀️"),
    (29.8, "120363000000000302", "me", "In"),
    (15, "120363000000000303", "Gil", "Anyone moved to Proxmox 9? Worth it?"),
    (14.9, "120363000000000303", "Ben", "Yes, the upgrade went smoothly. Just back up first"),
    (18, "120363000000000401", "Shira", "@me there's a PR waiting for you since Tuesday: https://example.com/acme/pr/482"),
    (17.9, "120363000000000401", "Omer", "Also design review on Sunday 10:00, the agenda is in the doc"),
    (17.5, "120363000000000401", "Shira", "Summary from the meeting: we're moving to one base image for all services. Objections by Thursday"),
    (6, "120363000000000402", "pager", "ALERT: disk usage 95% on build-runner-3"),
    (5.9, "120363000000000402", "Tal", "Checking"),
    (5.5, "120363000000000402", "Tal", "Cleaned, it was old artifacts. Opened a ticket to grow the disk https://example.com/acme/ticket/77"),
    (4, "120363000000000901", "bot", "ping"),
    (3, "120363000000000999", "Coach Shai", "Wednesday practice moves earlier, to 16:30"),
]
NOISE_EN = ["Good morning ☀️", "😂😂", "Thanks!", "👍", "[sticker]", "Great", "❤️", "haha true", "Amen", "Shabbat shalom"]


def build(path, now=None, lang="he"):
    now = now or time.time()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)
    con.executescript(open(os.path.join(os.path.dirname(__file__), "schema.sql"), encoding="utf-8").read())
    chats, script, noise, who_noise = (CHATS, SCRIPT, NOISE, ["אורית", "שירן", "Amit", "רינה", "Omer", "מאיה"]) if lang == "he" else \
        (CHATS_EN, SCRIPT_EN, NOISE_EN, ["Orit", "Shiran", "Amit", "Rina", "Omer", "Maya"])
    rnd = random.Random(7)
    rows = []
    for i, (h, key, who, text) in enumerate(script):
        chat = key + (P if len(key) < 15 else G)
        rows.append((f"m{i}", chat, who, text, now - h * 3600))
    for i in range(160):  # the chatter that makes groups hard to follow
        chat = rnd.choice([k for k in chats if k.endswith(G) and "901" not in k])
        rows.append((f"n{i}", chat, rnd.choice(who_noise),
                     rnd.choice(noise), now - rnd.uniform(1, 44) * 3600))
    for mid, chat, who, text, ts in rows:
        me = who == "me"
        media = text.startswith("[photo]") or text == "[sticker]"
        con.execute("insert into messages values (?,?,?,?,?,?,?,?,?)",
                    (mid, chat, "me" if me else "9725" + str(zlib.crc32(who.encode()) % 10**8).zfill(8) + P,
                     "" if me else who, int(me), int(ts), "" if text == "[sticker]" else text, int(media), ""))
    for jid, name in chats.items():
        con.execute("insert into contacts (jid, push_name) values (?, ?)", (jid, name))
    con.commit()
    return len(rows)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--lang" and a not in ("en", "he")]
    lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "he"
    print(build(args[0] if args else "demo/wa.db", lang=lang), "fictional messages written")
