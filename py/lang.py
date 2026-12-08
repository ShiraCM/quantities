"""English -> Hebrew for every fixed text the tool writes. tr(s, 'he') returns the Hebrew, or s if there is none.
Hebrew text in the PDF is laid out right to left with python-bidi (visual order, wrapped by line)."""
HE = {
 # chapters
 'General and site': 'כללי ואתר', 'Demolition': 'הריסה', 'Construction': 'בנייה', 'Plumbing': 'אינסטלציה', 'Electrical': 'חשמל',
 'Smart home and security': 'בית חכם ואבטחה', 'Air conditioning': 'מיזוג אוויר', 'Gypsum ceilings': 'תקרות גבס',
 'Carpentry and kitchen': 'נגרות ומטבח', 'Electric shutters': 'תריסים חשמליים',
 # units
 'LS': 'קומפ\'', 'unit': 'יח\'', 'm': 'מ"א', 'm²': 'מ"ר', 'point': 'נק\'', 'set': 'סט', 'circuit': 'מעגל',
 # rule descriptions
 'New exterior block wall 20 cm, plastered both sides': 'קיר בלוקים חיצוני חדש 20 ס"מ, טיח משני הצדדים',
 'New interior wall 10 cm, plastered both sides': 'קיר פנים חדש 10 ס"מ, טיח משני הצדדים',
 'Floor fill up to the new floor level': 'מילוי רצפה עד מפלס הרצפה החדש',
 'Outdoor balcony floor laid to fall to the drain': 'רצפת מרפסת בשיפוע אל הניקוז',
 'Interior door with frame': 'דלת פנים עם משקוף',
 'Water and drain point, per the fixture table on D-03': 'נקודת מים וניקוז, לפי טבלת הכלים בגיליון D-03',
 'Concealed 3-way diverter': 'אביק סמוי 3 דרך',
 'Concealed 4-way mixer for shower head and hand shower': 'סוללה סמויה 4 דרך לראש מקלחת ולמזלף',
 'Channel drain {h}': 'תעלת ניקוז {h}',
 'Gas point for the cooktop (licensed gas installer)': 'נקודת גז לכיריים (מתקין גז מוסמך)',
 'Condensate drain for an AC indoor unit': 'ניקוז עיבוי ליחידת מיזוג פנימית',
 'Double outlet +45': 'בית תקע כפול +45', 'Double outlet +{h}': 'בית תקע כפול +{h}',
 'Double outlet with USB': 'בית תקע כפול עם USB', 'Waterproof outlet (IP44)': 'בית תקע מוגן מים (IP44)',
 'Outlet on its own circuit (appliance)': 'בית תקע במעגל נפרד (מכשיר)', 'Cooker hood point': 'נקודה לקולט אדים',
 'Switch position': 'נקודת מפסק', 'Ceiling light point': 'נקודת מאור תקרה', 'Pendant light point': 'נקודה לגוף תאורה תלוי',
 'Recessed spot': 'ספוט שקוע', 'Waterproof recessed spot': 'ספוט שקוע מוגן מים',
 'Wall light point (mirror, bedside, outdoor)': 'נקודת תאורת קיר (מראה, ליד המיטה, חוץ)',
 'Low night light in the wall +30': 'תאורת לילה נמוכה בקיר +30', 'Motion sensor': 'גלאי נוכחות', 'Exhaust fan': 'מאוורר יניקה',
 'LED strip with driver, in the ceiling light gap': 'פס לד עם ספק, במרווח האור בתקרה',
 'LED strip with driver, in cabinets, shelves and closets': 'פס לד עם ספק, בארונות ובמדפים',
 'Black trimless line light (profile, LED, driver), flush in the gypsum': 'פס תאורה שחור שקוע בגבס, ללא מסגרת (פרופיל, לד, ספק)',
 'Water heater switch with timer': 'מפסק דוד עם שעון',
 'Shabbos switch (motion sensors off, night lights on the clock)': 'מפסק שבת (גלאים כבויים, תאורת לילה על שעון שבת)',
 'Intercom point': 'נקודת אינטרקום',
 'Electric shutter point: power at the box and a switch by the window': 'נקודת תריס חשמלי: הזנה בארגז ומפסק ליד החלון',
 'All-shutters switch': 'מפסק כל התריסים', 'Power and control cable to an AC indoor unit': 'הזנה וכבל פיקוד ליחידת מיזוג פנימית',
 'Smart keypad in place of each switch': 'לוחית חכמה במקום כל מפסק', 'Scene keypad': 'לוחית תרחישים', 'Smoke detector': 'גלאי עשן',
 'Heat detector': 'גלאי חום', 'Water leak sensor': 'חיישן הצפה', 'Gas detector with a shut-off valve on the gas line': 'גלאי גז עם ברז ניתוק בקו הגז',
 'Wi-Fi access point in the ceiling, wired': 'נקודת גישה Wi-Fi בתקרה, מחווטת', 'Security camera, outside': 'מצלמת אבטחה, חיצונית',
 'Smart lock on the front door': 'מנעול חכם בדלת הכניסה', 'Door contact (alarm)': 'מגע דלת (אזעקה)', 'Panic button': 'לחצן מצוקה',
 'Hidden ducted indoor unit': 'יחידה פנימית מוסתרת בתקרה', 'Supply slot or grille in the gypsum': 'סלוט או גריל אספקה בגבס',
 'Return grille 60x60 under the unit, opens for service': 'גריל יניקה 60x60 מתחת ליחידה, נפתח לשירות', 'Wall controller': 'שלט קיר',
 'Gypsum ceiling +{h}': 'תקרת גבס +{h}', 'Gypsum ceiling': 'תקרת גבס', 'Heights as marked on D-05; moisture-resistant (green) board in wet rooms': 'גבהים לפי D-05; לוח עמיד מים (ירוק) בחדרים רטובים',
 'Light gap 6 cm between the gypsum and the wall, for the hidden LED': 'מרווח אור 6 ס"מ בין הגבס לקיר, ללד הנסתר',
 'Recess for the flush line light profile': 'שקע לפרופיל פס התאורה', 'Electric shutter: motor, box and slats': 'תריס חשמלי: מנוע, ארגז ושלבים',
 # rule notes
 'About {len} m long x {wh} high; measure on site': 'כ-{len} מ\' אורך x {wh} מ\' גובה; למדוד באתר', 'Heights per D-03': 'גבהים לפי D-03',
 'Routes with the AC contractor': 'תוואי עם קבלן המיזוג', 'Bedside +60': 'ליד המיטה +60', 'Heights as marked on D-04': 'גבהים כמסומן ב-D-04',
 'Fitted with a smart keypad if chapter 6 is priced': 'עם לוחית חכמה אם פרק 6 מתומחר', 'Some may be existing points: see D-04': 'חלקן נקודות קיימות: ראו D-04',
 'Plus the outdoor unit circuit (chapter 7)': 'ובנוסף מעגל ליחידה החיצונית (פרק 7)', 'Sizes by the AC contractor': 'גדלים לפי קבלן המיזוג',
 'Moisture-resistant (green) board in wet rooms': 'לוח עמיד מים (ירוק) בחדרים רטובים', 'Sizes on site': 'מידות באתר',
 # bill
 'Bill of quantities': 'כתב כמויות', 'Summary': 'ריכוז', 'Check': 'בדיקה', 'Bill of quantities: summary': 'כתב כמויות: ריכוז',
 'No.': 'מס\'', 'Description': 'תיאור', 'Location': 'מיקום', 'Unit': 'יח\'', 'Qty': 'כמות', 'Unit price (₪)': 'מחיר יחידה (₪)',
 'Total (₪)': 'סה"כ (₪)', 'Unit price ₪': 'מחיר יחידה ₪', 'Total ₪': 'סה"כ ₪', 'Notes': 'הערות', 'From': 'מקור', 'Drawing': 'תוכנית', 'Added': 'נוסף ידנית',
 'Chapter': 'פרק', 'Sheet ': 'גיליון ', 'Subtotal: ': 'סה"כ ', 'see plan %d': 'ראו תוכנית %d', '%d places, ': '%d מקומות, ',
 'Total before VAT': 'סה"כ לפני מע"מ', 'VAT rate': 'שיעור מע"מ', 'VAT': 'מע"מ', 'Total including VAT': 'סה"כ כולל מע"מ', 'VAT %g%%': 'מע"מ %g%%',
 'drawings': 'גיליונות',
 'Fill in the yellow Unit price cells only (in ₪, before VAT). Totals and the Summary sheet update by themselves. "From: Drawing" lines were counted from the drawing and are marked on the plans in the PDF; check them on site before pricing.':
   'יש למלא רק את תאי מחיר היחידה הצהובים (בש"ח, לפני מע"מ). הסכומים וגיליון הריכוז מתעדכנים לבד. שורות שמקורן "תוכנית" נספרו מהשרטוט ומסומנות בתוכניות שבקובץ ה-PDF; יש לבדוק באתר לפני התמחור.',
 'Units: LS = lump sum, m = running metre, m² = square metre, point = wiring or plumbing point with its box.':
   'יחידות: קומפ\' = קומפלט, מ"א = מטר אורך, מ"ר = מטר רבוע, נק\' = נקודת חשמל או אינסטלציה עם הקופסה.',
 'Not included (priced separately once chosen): floor and wall tiles, sanitary ware and taps, appliances, light fittings, loose furniture and beds.':
   'לא כלול (יתומחר בנפרד אחרי הבחירה): ריצוף וחיפוי, כלים סניטריים וברזים, מכשירי חשמל, גופי תאורה, ריהוט ומיטות.',
 'The drawings take priority over this list. Contractors: tell us about anything you think is missing.':
   'השרטוטים קובעים על פני רשימה זו. קבלנים: ספרו לנו על כל דבר שלדעתכם חסר.',
 'Example of a filled-in line (not part of the totals):': 'דוגמה לשורה ממולאת (לא נכללת בסכומים):',
 'Example only: 150 is not a real price': 'דוגמה בלבד: 150 אינו מחיר אמיתי', 'see plan 8': 'ראו תוכנית 8',
 'Prices are filled in on the "Bill of quantities" sheet.': 'המחירים ממולאים בגיליון "כתב כמויות".', 'Prepared by %s.': 'הוכן על ידי %s.', 'the designer': 'המעצבת',
 '"From: Drawing" lines were counted from the drawing and are marked on the plans at the back. Write the unit price (₪, before VAT) and the line total for each item. Check quantities on site before pricing. Units: LS = lump sum, m = running metre, m² = square metre, point = wiring or plumbing point with its box.':
   'שורות שמקורן "תוכנית" נספרו מהשרטוט ומסומנות בתוכניות שבסוף. יש לרשום מחיר יחידה (₪, לפני מע"מ) וסה"כ לכל שורה. יש לבדוק כמויות באתר לפני התמחור. יחידות: קומפ\' = קומפלט, מ"א = מטר אורך, מ"ר = מטר רבוע, נק\' = נקודת חשמל או אינסטלציה עם הקופסה.',
 'Contractor name: ______________________     Date: ____________     Signature: ______________________':
   'שם הקבלן: ______________________     תאריך: ____________     חתימה: ______________________',
 'page %d of {nb}': 'עמוד %d מתוך {nb}',
 'Plan %d · %s: where each counted line is': 'תוכנית %d · %s: איפה כל שורה שנספרה',
 '%s · %s · read with sheet %s. Each circle is one item; the number is its line in chapter %d.':
   '%s · %s · לקרוא עם גיליון %s. כל עיגול הוא פריט אחד; המספר הוא השורה שלו בפרק %d.',
 'Lines on this plan': 'השורות בתוכנית זו',
 'For the designer: how this list was made': 'למעצבת: איך נבנתה הרשימה',
 'Counted from %s. Lines marked "Drawing" come from the symbols; "Added" lines were typed in by hand.':
   'נספר מתוך %s. שורות "תוכנית" נספרו מהסמלים; שורות "נוסף ידנית" הוקלדו ביד.',
 'Symbols on trade layers that no rule recognised (check these by hand):': 'סמלים בשכבות המקצועות שלא זוהו (לבדוק ביד):',
 # descriptions
 'Room by room: every trade': 'חדר אחר חדר: כל המקצועות', 'Trade by trade: room by room': 'מקצוע אחר מקצוע: חדר אחר חדר',
 'Made from the drawing: every symbol is placed in its room and counted; heights are in cm from the finished floor. "On the drawing" repeats the notes written on the plans. Lines added by hand are included. The drawings take priority; check on site.':
   'הופק מהשרטוט: כל סמל משויך לחדר שלו ונספר; גבהים בס"מ מהרצפה הגמורה. "בתוכנית" מצטט את ההערות שכתובות על התוכניות. שורות שנוספו ביד כלולות. השרטוטים קובעים; יש לבדוק באתר.',
 'On the drawing: ': 'בתוכנית: ', ' in all': ' בסך הכול', 'Room': 'חדר', 'Trade': 'מקצוע', 'Item': 'פריט', 'Room by room': 'חדר אחר חדר', 'Trade by trade': 'מקצוע אחר מקצוע', 'Whole apartment': 'כל הדירה', ' at ': ' בגובה ', '  ·  sheet ': '  ·  גיליון ',
}
ROOMS_HE = {'Entrance': 'כניסה', 'Living and dining': 'סלון ופינת אוכל', 'Outdoor balcony': 'מרפסת', 'Kitchen': 'מטבח', 'Hallway': 'מסדרון',
            'Laundry and linen': 'כביסה ומצעים', 'Toilet room': 'חדר שירותים', 'Main bathroom': 'חדר רחצה', 'Safe room': 'ממ"ד', 'Room 203': 'חדר 203',
            'Suite': 'יחידת הורים', 'Suite bathroom': 'חדר רחצה הורים', 'Pesach room': 'חדר פסח'}

def tr(s, lang):
    return HE.get(s, s) if lang == 'he' else s

def visual(pdf, text, width):
    """Hebrew for fpdf2: wrap in logical order to the width (mm), then reorder each line for display."""
    from bidi.algorithm import get_display
    out = []
    for para in str(text).split('\n'):
        words, line = para.split(' '), ''
        for w in words:
            t = (line + ' ' + w).strip()
            if line and pdf.get_string_width(t) > width: out.append(line); line = w
            else: line = t
        out.append(line)
    return '\n'.join(get_display(l) for l in out)
