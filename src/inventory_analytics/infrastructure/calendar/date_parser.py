from ...domain.models.value_objects.jalali_date import JalaliDate

def parse_date(date_str: str) -> JalaliDate:
    return JalaliDate.from_string(date_str)