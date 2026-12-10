public struct PresentationStrings {
    let baseLanguageCode: String
    var isRussian: Bool { self.baseLanguageCode.hasPrefix("ru") }

    // MONTH_VALUES

    func UserInfo_Age(_ years: Int32) -> String {
        let format: String
        if self.isRussian {
            if years % 10 == 1 && years % 100 != 11 {
                format = "RUSSIAN_ONE"
            } else if (2 ... 4).contains(years % 10) && !(12 ... 14).contains(years % 100) {
                format = "RUSSIAN_FEW"
            } else {
                format = "RUSSIAN_MANY"
            }
        } else {
            format = years == 1 ? "ENGLISH_ONE" : "ENGLISH_OTHER"
        }
        return format.replacingOccurrences(of: "%@", with: String(years))
    }
}

@main struct ProfileBirthdayFormatTests {
    static func main() {
        let russian = PresentationStrings(baseLanguageCode: "ru")
        let regionalRussian = PresentationStrings(baseLanguageCode: "ru-RU")
        let english = PresentationStrings(baseLanguageCode: "en")
        let calendar = gregorianCalendarForBirthdayCalculations()
        func date(_ year: Int, _ month: Int, _ day: Int) -> Date {
            calendar.date(from: DateComponents(year: year, month: month, day: day))!
        }

        let months = ["января", "февраля", "марта", "апреля", "мая", "июня",
                      "июля", "августа", "сентября", "октября", "ноября", "декабря"]
        for (index, month) in months.enumerated() {
            let birthday = TelegramBirthday(day: 19, month: Int32(index + 1), year: nil)
            precondition(nagramiXStringForProfileBirthday(birthday, strings: russian) == "19 \(month)")
        }
        let july = TelegramBirthday(day: 19, month: 7, year: nil)
        let june = TelegramBirthday(day: 7, month: 6, year: 1995)
        let juneBirthday = date(2026, 6, 7)
        precondition(nagramiXStringForProfileBirthday(july, strings: regionalRussian) == "19 июля")
        precondition(nagramiXStringForProfileBirthday(june, strings: russian, now: juneBirthday) == "7 июня 1995 года (31 год)")
        precondition(nagramiXStringForProfileBirthday(june, strings: regionalRussian, now: juneBirthday.addingTimeInterval(-1)) == "7 июня 1995 года (30 лет)")
        let englishDate = nagramiXStringForProfileBirthday(june, strings: english, now: juneBirthday)
        precondition(englishDate.contains("June") && englishDate.contains("1995") && englishDate.hasSuffix("(31 years old)"))
        precondition(!nagramiXStringForProfileBirthday(july, strings: english).contains("2000"))

        let withYear = TelegramBirthday(day: 19, month: 7, year: 1990)
        for (year, expectedAge) in [(1990, "0 лет"), (2011, "21 год"), (2012, "22 года"), (2015, "25 лет"), (2021, "31 год")] {
            precondition(nagramiXStringForProfileBirthday(withYear, strings: russian, now: date(year, 7, 19)) ==
                         "19 июля 1990 года (\(expectedAge))")
        }
        precondition(nagramiXStringForProfileBirthday(withYear, strings: russian, now: date(1990, 7, 18)) == "19 июля 1990 года")
        let leapBirthday = TelegramBirthday(day: 29, month: 2, year: nil)
        precondition(nagramiXStringForProfileBirthday(leapBirthday, strings: russian) == "29 февраля")
        let invalid = TelegramBirthday(day: 30, month: 2, year: 1995)
        precondition(nagramiXStringForProfileBirthday(invalid, strings: russian) == "30 фев 1995")
        precondition(stringForCompactBirthday(july, strings: russian) == "19 июл")
        print("Profile birthdays passed for all months, local midnight, age forms and dates without a year")
    }
}
