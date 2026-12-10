"""Verify the approved birthday row for both Telegram 13.5 profile screens."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from retained_audio_on_device import PORT, peel_stages
from validate_local_copy_delivery import execute, run
from validate_quick_format import block

PRESENCE = 'submodules/TelegramStringFormatting/Sources/PresenceStrings.swift'
PEER = 'submodules/TelegramUI/Components/PeerInfo'
LEGACY = PEER + '/PeerInfoScreen/Sources/PeerInfoProfileItems.swift'
ADAPTER = PEER + '/ProfileScreen/Sources/ProfileSnapshotAdapter.swift'
PATCH = PORT / 'profile-birthday-format.patch'
TEST = Path(__file__).with_name('tests') / 'NagramiXProfileBirthday.swift'
APP = 'Telegram/Telegram-iOS'
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
          'September', 'October', 'November', 'December')


def plan():
    checkpoint = json.loads(PATCH.with_suffix('.json').read_text())
    assert set(checkpoint['inputs']) == set(checkpoint['outputs']) == {PRESENCE, LEGACY, ADAPTER}
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == checkpoint['patch_sha256']
    return checkpoint


def previous_sources(source):
    checkpoint = plan()
    paths = [path for path, digest in checkpoint['outputs'].items() if (source / path).is_file()
             and hashlib.sha256((source / path).read_bytes()).hexdigest() == digest]
    if not paths:
        return {}
    with tempfile.TemporaryDirectory(prefix='before-profile-birthday-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        run(['git', 'add', '--', *paths], cwd=source, env=env)
        return peel_stages(source, env, paths, [(checkpoint, PATCH)])


def string_value(catalog, key):
    value, = re.findall(r'(?m)^"' + re.escape(key) + r'" = "([^"\n]*)";$', catalog)
    return value


def fixture(source, russian):
    presence = (source / PRESENCE).read_text()
    locale = (source / 'submodules/TelegramStringFormatting/Sources/Locale.swift').read_text()
    birthday = (source / 'submodules/TelegramCore/Sources/TelegramEngine/Peers/Birthdays.swift').read_text()
    english = (source / APP / 'en.lproj/Localizable.strings').read_text()
    age_keys = {
        'RUSSIAN_ONE': string_value(russian, 'UserInfo.Age_1'),
        'RUSSIAN_FEW': string_value(russian, 'UserInfo.Age_3_10'),
        'RUSSIAN_MANY': string_value(russian, 'UserInfo.Age_many'),
        'ENGLISH_ONE': string_value(english, 'UserInfo.Age_1'),
        'ENGLISH_OTHER': string_value(english, 'UserInfo.Age_any'),
    }
    test = TEST.read_text()
    for key, value in age_keys.items():
        test = test.replace(key, value)
    months = []
    for month in MONTHS:
        key = 'Month.Short' + month
        ru = json.dumps(string_value(russian, key), ensure_ascii=False)
        en = json.dumps(string_value(english, key), ensure_ascii=False)
        months.append(f'    var Month_Short{month}: String {{ self.isRussian ? {ru} : {en} }}')
    return '\n'.join((
        'import Foundation',
        block(birthday, 'public final class TelegramBirthday:'),
        block(locale, 'private let systemLocaleRegionSuffix:') + '()',
        block(locale, 'public func localeWithStrings('),
        *(block(presence, marker) for marker in (
            'func monthAtIndex(', 'func gregorianCalendarForBirthdayCalculations()',
            'public func stringForCompactBirthday(', 'public func nagramiXStringForProfileBirthday(',
            'func ageForBirthday(_ birthday: TelegramBirthday, now: Date, calendar: Calendar)',
        )),
        block(presence, 'public func ageForBirthday(_ birthday: TelegramBirthday)'),
        test.replace('// MONTH_VALUES', '\n'.join(months)),
    ))


def validate(source, swiftc, work):
    for path, digest in plan()['outputs'].items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
        run([swiftc, '-frontend', '-parse', source / path])

    legacy = (source / LEGACY).read_text()
    adapter = (source / ADAPTER).read_text()
    v2 = (source / PEER / 'ProfileScreen/Sources/ProfileScreenComponent.swift').read_text()
    assert 'text: nagramiXStringForProfileBirthday(birthday, strings: presentationData.strings)' in legacy
    birthday_row, = (line for line in legacy.splitlines() if 'id: ItemBirthdate' in line)
    assert 'textBehavior: .multiLine(maxLines: 0, enabledEntities: [])' in birthday_row
    assert 'stringForCompactBirthday' not in birthday_row
    assert 'ProfileBirthday(text: nagramiXStringForProfileBirthday(value, strings: strings)' in adapter
    assert 'Profile_Username' in legacy and 'Profile_Username' in v2
    assert 'UserInfo_Birthday' in birthday_row and 'UserInfo_Birthday' in v2
    russian = (source / APP / 'ru.lproj/Localizable.strings').read_text()
    assert string_value(russian, 'Profile.Username') == 'Имя пользователя'
    assert string_value(russian, 'UserInfo.Birthday') == 'День рождения'
    for result in execute(swiftc, work, 'ProfileBirthdayFormat', fixture(source, russian)):
        print(result['mode'], result['output'], flush=True)
