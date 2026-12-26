"""Independent inputs for four CPython library regressions."""


def example(key, m, i):
    """Return a callable. Each invocation receives a freshly loaded module."""
    if key == "a_padding":
        numerator, denominator, spec = (
            (7, 4, "0=11,.2f"),
            (7, 4, "011,.2f"),
            (-41, 8, "0=12_.3f"),
            (29, 2, "0=+12,.1F"),
            (1, 8, "0= 14,.2E"),
            (25, 4, "0=14_.4g"),
            (3, 16, "0=10,.0%"),
            (7, 2, "0=#12,.0f"),
            (37, 32, "0=16,.6_F"),
            (-9, 2, "0>11,.2f"),
            (11, 4, "x=11,.2f"),
            (2469, 2, "0=5,.2f"),
        )[i]
        return lambda: format(m.Fraction(numerator, denominator), spec)

    if key == "a_year":
        kind, fields, spec = (
            ("time", (14, 36, 5), "%Y-%m-%d %H:%M"),
            ("time", (14, 36, 5), "%y-%m-%d %H:%M"),
            ("time", (0, 0), "%C"),
            ("time", (23, 59, 59), "%G-W%V-%u"),
            ("time", (7, 10), "%F at %H:%M"),
            ("time", (9, 8, 7, 654321), "%H:%M:%S.%f [%Y]"),
            ("time", (10, 3), "%%F %F %%Y %Y"),
            ("time", (12, 0), "%C%y %Y/%G"),
            ("time", (1, 2), "%%Y %%F %H:%M"),
            ("date", (2023, 1, 1), "%G/%Y"),
            ("date", (2024, 2, 29), "%F %C"),
            ("datetime", (1999, 12, 31, 22, 5), "%F %H:%M"),
        )[i]
        return lambda: getattr(m, kind)(*fields).strftime(spec)

    if key == "a_iso":
        kind, value = (
            ("date", "2024- 3-07"),
            ("date", "2024-03-07"),
            ("date", "2024-03-+7"),
            ("date", "2024-W 9-2"),
            ("date", "2_24-01-20"),
            ("time", " 9:15:00"),
            ("time", "12:４５:08"),
            ("datetime", "２０２５-04-30T13:15"),
            ("datetime", "2024-03-07T11: 5:00"),
            ("datetime", "2024-03-07 11:15:00+02: 5"),
            ("datetime", "2024-03-07·11:15:00.520+02:15"),
            ("date", "2024W092"),
        )[i]
        return lambda: getattr(m, kind).fromisoformat(value).isoformat()

    if key == "a_month":
        # Keep the month spellings local to the fresh parser module.
        locale_time = m._TimeRE_cache.locale_time
        locale_time.f_month = [""] + [
            name.lower() for name in
            "Yanvar Fevral Mart Aprel May İyun İyul Avqust Sentyabr Oktyabr Noyabr Dekabr".split()
        ]
        locale_time.a_month = [""] + [
            name.lower() for name in
            "Yan Fev Mar Apr May İyn İyl Avq Sen Okt Noy Dek".split()
        ]
        m._TimeRE_cache = m.TimeRE(locale_time)
        value, spec = (
            ("08 İyun 2025", "%d %B %Y"),
            ("08 Mart 2025", "%d %B %Y"),
            ("2026-İyul-12", "%Y-%B-%d"),
            ("İYUN 2024", "%B %Y"),
            ("2022/İyn/14", "%Y/%b/%d"),
            ("12.İyl.2026", "%d.%b.%Y"),
            ("İYL 2020", "%b %Y"),
            ("08 i\u0307yun 2025", "%d %B %Y"),
            ("2026-i\u0307yl-07", "%Y-%b-%d"),
            ("29 FEVRAL 2024", "%d %B %Y"),
            ("Dek 2025", "%b %Y"),
            ("31 İyun 2024", "%d %B %Y"),
        )[i]
        return lambda: m._strptime(value, spec)[0][:3]

    raise KeyError(key)
