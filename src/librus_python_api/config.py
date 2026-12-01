"""Central network route catalogue and transport configuration.

Add fixed upstream paths here, never in parsers or account methods. The catalogue
records source-informed routes with explicit offline/live evidence separation.
There is intentionally no public arbitrary authenticated URL interface.
"""

import base64
import calendar
import json
import re
import ssl
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from html import escape
from types import MappingProxyType
from typing import Annotated, Any, Literal, Self
from urllib.parse import urlencode, urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)

from librus_python_api import __version__
from librus_python_api.exceptions import ErrorKind, LibrusError
from librus_python_api.models import (
    AttendanceView,
    GradeView,
    HomeworkRangeRequest,
    MessageFolder,
    ModernRecipientReference,
    ModernSendSubmission,
    RecipientReference,
    SendSubmission,
)

HttpMethod = Literal["GET", "POST"]


class SideEffect(StrEnum):
    NONE = "none"
    AUTHENTICATION = "authentication"
    MARK_READ = "mark_read"
    CONSUME_EVENTS = "consume_events"
    SEND_MESSAGE = "send_message"
    SELECT_VIEW = "select_view"


class Evidence(StrEnum):
    SYNTHETIC_ONLY = "synthetic_only"
    SOURCE_INFORMED = "source_informed"
    INDEPENDENTLY_OBSERVED = "independently_observed"


@dataclass(frozen=True, slots=True)
class Endpoint:
    """Fixed route metadata, not a claim that an HTTP verb is retry-safe.

    Evidence describes the source of the wire contract, not live compatibility
    at any later date. Every future endpoint also needs a contract evidence note.
    """

    operation_id: str
    method: HttpMethod
    path: str
    side_effect: SideEffect
    retry_safe: bool
    evidence: Evidence
    origin: Literal["synergia", "api", "download", "messages"] = "synergia"

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,79}", self.operation_id):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        if self.method not in ("GET", "POST"):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        if not re.fullmatch(r"/(?:[A-Za-z0-9_{}.-]+/)*[A-Za-z0-9_{}.-]*", self.path):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        if any(segment in (".", "..") for segment in self.path.split("/")):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        if len(self.path) > 256:
            raise LibrusError(ErrorKind.INVALID_INPUT)
        if not isinstance(self.side_effect, SideEffect):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        if not isinstance(self.evidence, Evidence):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        if type(self.retry_safe) is not bool:
            raise LibrusError(ErrorKind.INVALID_INPUT)
        if self.side_effect != SideEffect.NONE and self.retry_safe:
            raise LibrusError(ErrorKind.INVALID_INPUT)
        if self.origin not in ("synergia", "api", "download", "messages"):
            raise LibrusError(ErrorKind.INVALID_INPUT)


# Future login, JSON, messaging, and HTML routes all belong in this catalogue.
# Contract checks compare every method/path against the versioned OpenAPI YAML.
UPSTREAM_ORIGINS = MappingProxyType(
    {
        "synergia": "https://synergia.librus.pl",
        "api": "https://api.librus.pl",
        "download": "https://sandbox.librus.pl",
        "messages": "https://wiadomosci.librus.pl",
    }
)
OAUTH_QUERY = (("client_id", "46"),)
SESSION_COOKIE = "oauth_token"
AUTH_COOKIES = frozenset({SESSION_COOKIE, "DZIENNIKSID", "SDZIENNIKSID"})
USER_AGENT = f"librus-python-api/{__version__} (independent client)"
ENDPOINTS: Mapping[str, Endpoint] = MappingProxyType(
    {
        item.operation_id: item
        for item in (
            Endpoint(
                "modern_launch",
                "GET",
                "/wiadomosci3",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "modern_handoff",
                "GET",
                "/{namespace}/MultiDomainLogon/token/{token}/login/{login}/target/{target}/from/{source}",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_identity",
                "GET",
                "/api/me",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_recipient_types",
                "GET",
                "/api/receivers/types",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_recipients",
                "GET",
                "/api/receivers/groups/students-and-attendants",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_send_message",
                "POST",
                "/api/messages",
                SideEffect.SEND_MESSAGE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_school_recipients",
                "GET",
                "/api/receivers/groups/school-employees",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_class_parents",
                "GET",
                "/api/receivers/groups/class-parents",
                SideEffect.NONE,
                False,
                Evidence.SOURCE_INFORMED,
                "messages",
            ),
            Endpoint(
                "modern_messages_received",
                "GET",
                "/api/inbox/messages",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_messages_sent",
                "GET",
                "/api/outbox/messages",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_archive_messages_received",
                "GET",
                "/api/archive/inbox/messages",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_archive_messages_sent",
                "GET",
                "/api/archive/outbox/messages",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_unread_counts",
                "GET",
                "/api/inbox/unreadMessagesCount",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_senders",
                "GET",
                "/api/inbox/messages/senders",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_receivers",
                "GET",
                "/api/outbox/messages/receivers",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_teacher_subjects",
                "GET",
                "/api/receivers/student-subjects",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_content_received",
                "GET",
                "/api/inbox/messages/{id}",
                SideEffect.MARK_READ,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_content_sent",
                "GET",
                "/api/outbox/messages/{id}",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "consume_schedule_events",
                "GET",
                "/terminarz/dodane_od_ostatniego_logowania",
                SideEffect.CONSUME_EVENTS,
                False,
                Evidence.SOURCE_INFORMED,
            ),
            Endpoint(
                "attachment_resolve",
                "GET",
                "/wiadomosci/pobierz_zalacznik/{message_id}/{file_id}",
                SideEffect.NONE,
                False,
                Evidence.SOURCE_INFORMED,
            ),
            Endpoint(
                "attachment_download",
                "GET",
                "/GetFile/{key}/get",
                SideEffect.NONE,
                False,
                Evidence.SOURCE_INFORMED,
                "download",
            ),
            Endpoint(
                "login_portal",
                "GET",
                "/loguj/portalRodzina",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "modern_attachment_resolve",
                "GET",
                "/api/attachments/{file_id}/messages/{message_id}",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "messages",
            ),
            Endpoint(
                "modern_archive_attachment_resolve",
                "GET",
                "/api/archive/attachments/{file_id}/messages/{message_id}",
                SideEffect.NONE,
                False,
                Evidence.SOURCE_INFORMED,
                "messages",
            ),
            Endpoint(
                "login_authorization",
                "GET",
                "/OAuth/Authorization",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "api",
            ),
            Endpoint(
                "login_submit",
                "POST",
                "/OAuth/Authorization",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "api",
            ),
            Endpoint(
                "login_continue",
                "GET",
                "/OAuth/Authorization/2FA",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "api",
            ),
            Endpoint(
                "login_callback",
                "GET",
                "/loguj",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.SYNTHETIC_ONLY,
            ),
            Endpoint(
                "login_perform",
                "GET",
                "/OAuth/Authorization/PerformLogin",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "api",
            ),
            Endpoint(
                "login_grant",
                "GET",
                "/OAuth/Authorization/Grant",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
                "api",
            ),
            Endpoint(
                "login_landing",
                "GET",
                "/",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.SYNTHETIC_ONLY,
            ),
            # Accepted only as a redirect target during login. Never requested
            # directly: it answers parent logins with 403.
            Endpoint(
                "login_student_landing",
                "GET",
                "/uczen/index",
                SideEffect.AUTHENTICATION,
                False,
                Evidence.SOURCE_INFORMED,
            ),
            Endpoint(
                "identity",
                "GET",
                "/gateway/api/2.0/Me",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "student_information",
                "GET",
                "/informacja",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "final_grades",
                "GET",
                "/przegladaj_oceny/uczen",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "grades",
                "POST",
                "/przegladaj_oceny/uczen",
                SideEffect.SELECT_VIEW,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "grade_detail",
                "GET",
                "/przegladaj_oceny/szczegoly/{id}",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            # Gateway reads behind the grades page's new-schema descriptive
            # table. Routes and field names come from public client code and the
            # official page script; one authorized read parsed four records.
            Endpoint(
                "descriptive_token_info",
                "GET",
                "/gateway/api/2.0/Auth/TokenInfo",
                SideEffect.NONE,
                True,
                Evidence.SOURCE_INFORMED,
            ),
            Endpoint(
                "descriptive_user_info",
                "GET",
                "/gateway/api/2.0/Auth/UserInfo/{id}",
                SideEffect.NONE,
                True,
                Evidence.SOURCE_INFORMED,
            ),
            # A read sent as POST with the fixed JSON body `{}`; it is never
            # replayed, although it changes nothing that is known.
            Endpoint(
                "descriptive_partial_grades",
                "POST",
                "/gateway/api/2.0/Auth/DescriptiveGradingSystem/PartialGrades/Student/{id}",
                SideEffect.NONE,
                False,
                Evidence.SOURCE_INFORMED,
            ),
            Endpoint(
                "descriptive_subjects",
                "GET",
                "/gateway/api/3.0/Auth/Subjects",
                SideEffect.NONE,
                True,
                Evidence.SOURCE_INFORMED,
            ),
            Endpoint(
                "descriptive_users",
                "GET",
                "/gateway/api/2.0/Users",
                SideEffect.NONE,
                True,
                Evidence.SOURCE_INFORMED,
            ),
            Endpoint(
                "attendance",
                "POST",
                "/przegladaj_nb/uczen",
                SideEffect.SELECT_VIEW,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "attendance_detail",
                "GET",
                "/przegladaj_nb/szczegoly/{id}",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "class_free_days",
                "GET",
                "/gateway/api/2.0/ClassFreeDays",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            # The e-Justifications list as the page shows it unfiltered. Both
            # parent logins got it, both student logins the "Brak dostępu"
            # page (2026-11-13). The filter form's POST is not used.
            Endpoint(
                "justifications",
                "GET",
                "/eusprawiedliwienia",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "gateway_attendance",
                "GET",
                "/gateway/api/2.0/Attendances",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "attendance_lessons",
                "GET",
                "/gateway/api/2.0/Lessons",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "attendance_subjects",
                "GET",
                "/gateway/api/2.0/Subjects",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            # Read only when a record's type is outside ATTENDANCE_TYPE_KINDS.
            # Shape from public client sources and a public sample (custom
            # types name their standard type); not yet seen on an owner login.
            Endpoint(
                "attendance_types",
                "GET",
                "/gateway/api/2.0/Attendances/Types",
                SideEffect.NONE,
                True,
                Evidence.SOURCE_INFORMED,
            ),
            Endpoint(
                "attendance_lesson",
                "GET",
                "/gateway/api/2.0/Lessons/{id}",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "attendance_subject",
                "GET",
                "/gateway/api/2.0/Subjects/{id}",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "timetable",
                "POST",
                "/przegladaj_plan_lekcji",
                SideEffect.SELECT_VIEW,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "announcements",
                "GET",
                "/ogloszenia",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "school_year_archive",
                "GET",
                "/archiwum",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "agenda",
                "POST",
                "/terminarz/",
                SideEffect.SELECT_VIEW,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "agenda_detail",
                "GET",
                "/terminarz/szczegoly/{id}",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "homework",
                "POST",
                "/moje_zadania",
                SideEffect.SELECT_VIEW,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "completed_lessons",
                "POST",
                "/zrealizowane_lekcje",
                SideEffect.SELECT_VIEW,
                False,
                Evidence.SOURCE_INFORMED,
            ),
            # Internal ordinary-read discovery only. No public note capability is
            # enabled until independently observed populated semantics exist.
            Endpoint(
                "behaviour_notes_probe",
                "GET",
                "/uwagi",
                SideEffect.NONE,
                False,
                Evidence.SOURCE_INFORMED,
            ),
            Endpoint(
                "homework_detail",
                "GET",
                "/moje_zadania/podglad/{id}",
                SideEffect.NONE,
                True,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "messages_received",
                "POST",
                "/wiadomosci/1/5",
                SideEffect.SELECT_VIEW,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "messages_sent",
                "POST",
                "/wiadomosci/1/6",
                SideEffect.SELECT_VIEW,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "send_message",
                "POST",
                "/wiadomosci/1/6",
                SideEffect.SEND_MESSAGE,
                False,
                Evidence.SOURCE_INFORMED,
            ),
            Endpoint(
                "recipient_groups",
                "GET",
                "/wiadomosci/2/6",
                SideEffect.SELECT_VIEW,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "message_content_received",
                "GET",
                "/wiadomosci/1/5/{id}",
                SideEffect.MARK_READ,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "message_content_sent",
                "GET",
                "/wiadomosci/1/6/{id}",
                SideEffect.NONE,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
            Endpoint(
                "recipients",
                "POST",
                "/getRecipients",
                SideEffect.SELECT_VIEW,
                False,
                Evidence.INDEPENDENTLY_OBSERVED,
            ),
        )
    }
)
# Semantic HTML labels are configuration, not positional parser assumptions.
PROFILE_LABELS = MappingProxyType(
    {
        "Uczeń": "name",
        "Imię i nazwisko": "name",
        "Imię i nazwisko ucznia": "name",
        "Klasa": "class_name",
        "Numer w dzienniku": "register_number",
        "Nr w dzienniku": "register_number",
        "Wychowawca": "tutor",
        "Szkoła": "school",
    }
)
# Rows the information page lists for the login's own user after the
# student's rows (observed); never read, named by failure diagnostics.
PROFILE_OWNER_LABELS = ("Imię i nazwisko użytkownika", "Login", "Hasło")
# The page header shows the lucky number as `span.luckyNumber > b` (observed
# 2026-10-29). "?" there is reported where no number is drawn, for a school
# without lucky numbers and possibly on days without a draw; neither it nor
# an empty marker has been observed.
PROFILE_LUCKY_NUMBER_CLASS = "luckyNumber"
# For a session it no longer knows, Synergia answers every page read with 200
# and a page whose only heading is "Brak dostępu" (`h2.inside`), without the
# signed-in menu, not with a login redirect (observed 2026-10-29). A signed-in
# user's timetable page has no menu either, so the heading is required too.
LOGGED_IN_PAGE_MARKER = "graphic-menu"
LOGGED_OUT_HEADING = "Brak dostępu"
PROFILE_LUCKY_NUMBER_DISABLED = "?"

# HTML summary headers omit the two leading body cells: expander and subject.
# These labels/layout rules are source-informed requirements, not live evidence.
GRADE_SUMMARY_HEADERS = MappingProxyType(
    {
        "Ocena śródroczna z pierwszego okresu": "midterm",
        "Przewidywana ocena roczna": "predicted_annual",
        "Ocena roczna": "annual",
    }
)
GRADE_BODY_PREFIX_COLUMNS = 2
GRADE_MAX_COLUMNS = 64
GRADE_MAX_SUBJECTS = 128
GRADE_MAX_VALUE_LENGTH = 1024
GRADE_MERGED_SUBJECTS = frozenset({"Zachowanie"})
# Cell spans of the behaviour row reported in #189 (2026-11-21): the last cell
# covers the annual average, the annual grade and one column the header lacks.
GRADE_BEHAVIOUR_OVERFLOW_SPANS = (1, 1, 2, 1, 2, 1, 3)
GRADE_INLINE_DETAIL_LABEL = "Ocena"
# Tooltip fields whose free text may continue on unlabelled lines. A teacher's
# multi-line grade comment was observed on 2026-10-27. A formative mirror's
# assessment text after `Ocena` also spans lines (2026-11-08, markup.py).
# In a descriptive grade the skill after `Umiejętność` wrapped onto a line of
# its own (librus-mcp#136); its sibling `Obszar oceniania` is the same kind of
# curriculum text and continues the same way.
TOOLTIP_MULTILINE_LABELS = frozenset({"Komentarz", "Obszar oceniania", "Umiejętność"})
# Labels a tooltip may repeat. In the week view a correction listed
# `Poprawa oceny` twice, both naming the same original grade, the first ending
# in a comma; the all view showed it once (2026-11-08). The tooltip is no
# record of which grades were corrected: correction brackets are.
TOOLTIP_REPEATABLE_LABELS = frozenset({"Poprawa oceny"})
# Tooltip labels observed on grade, attendance and point pages. Diagnostics
# show only these by name; any other label is masked as teacher-entered text.
TOOLTIP_LABELS = frozenset(
    {
        "Czy wycieczka",
        "Data",
        "Data realizacji",
        "Data wystawienia",
        "Data zapowiedzi",
        "Dodał",
        "Godzina lekcyjna",
        "Kategoria",
        "Komentarz",
        "Lekcja",
        "Licz do puli",
        "Licz do wyniku",
        "Licz do średniej",
        "Maksymalna ilość punktów",
        "Nauczyciel",
        "Obowiązek wyk. zadania",
        "Obszar oceniania",
        "Ocena",
        "Poprawa oceny",
        "Rodzaj",
        "Suma punktów",
        "Temat zajęć",
        "Umiejętność",
        "Waga",
        "Zakres do",
        "Zakres od",
    }
)
# A point-grade ("Oceny punktowe") table marks each subject row's expander image
# with this ID; ordinary grade rows use `przedmioty_<id>_node`.
GRADE_POINT_ROW_NODE = re.compile(r"przedmioty_OP_[0-9A-Za-z_]{1,64}_node")
GRADE_VIEW_FIELDS = MappingProxyType(
    {
        "all": "zmiany_logowanie_wszystkie",
        "week": "zmiany_logowanie_tydzien",
        "last_login": "zmiany_logowanie",
    }
)
GRADE_CURRENT_HEADER = "Oceny bieżące"
GRADE_EMPTY_MARKERS = frozenset({"", "-", "Brak ocen"})
# The all view wraps a corrected grade and its correction in a bare <span>
# directly in the grade cell: its text is "[", its children are the grade
# boxes in page order (original first) and the last box's tail is "]" (owner
# logins, structure-only, 2026-11-08). The week view showed no brackets, even
# with the original in the same cell. Groups of more than two are accepted.
GRADE_CORRECTION_BRACKETS = ("[", "]")
GRADE_AVERAGE_HEADERS = MappingProxyType(
    {"Średnia ocen": 1, "Średnia ocen z drugiego okresu": 2, "Średnia roczna": 0}
)
# Point tables label their period results by visible text, not by title. Only
# "Wyn.I" was observed (owner-relayed screenshot, 2026-10-27); the others
# follow the same period naming as the ordinary I/II/R summary columns.
GRADE_POINT_RESULT_HEADER = re.compile(r"Wyn\.\s?(I|II|R)")
GRADE_POINT_RESULT_PERIODS = MappingProxyType({"I": 1, "II": 2, "R": 0})
GRADE_MAX_RECORDS = 2048
GRADE_MAX_METADATA_LENGTH = 8192
GRADE_MAX_METADATA_FIELDS = 32
# Non-blank tooltip lines. Free text may span more lines than the tooltip has
# fields (librus-mcp#136); each line is parsed on its own, so lines stay bounded.
GRADE_MAX_METADATA_LINES = 256
GRADE_MAX_WINDOW_DAYS = 371
GRADE_PERIOD_HEADERS = MappingProxyType(
    {
        "Ocena śródroczna z pierwszego okresu": 1,
        "Ocena śródroczna z drugiego okresu": 2,
        "Ocena roczna": 0,
    }
)
# New-schema descriptive grading: the page renders this table with empty
# `gradesCell` semester cells, which its script fills from the gateway routes
# above, with bare semester text, or with grade boxes and filled detail rows;
# the last two need no gateway read.
DESCRIPTIVE_TABLE_CLASS = "newSchemaGradesByStudentTable"
DESCRIPTIVE_ROW_CLASS = "studentRow"
DESCRIPTIVE_DETAILS_ROW_CLASS = "studentGradesDetailsRow"
DESCRIPTIVE_DETAILS_CELL_CLASS = "studentGradesDetailsCell"
# A filled detail row's table (2026-11-15, reported page, #173): these column
# labels, then per period a heading row with one `DESCRIPTIVE_PERIOD_LABELS` cell and
# either `detail-grades` rows or one empty-marker row.
DESCRIPTIVE_DETAIL_COLUMNS = (
    "Ocena",
    "K",
    "Obszar oceniania",
    "Umiejętność",
    "Data",
    "Nauczyciel",
    "Treść oceny",
    "Dodał",
)
DESCRIPTIVE_DETAIL_GRADE_ROW_CLASS = "detail-grades"
DESCRIPTIVE_PERIOD_LABELS = MappingProxyType({"Okres 1": 1, "Okres 2": 2})
# Gateway account and student identifiers are opaque strings, unlike every
# other `{id}` route, which takes a numeric ID.
DESCRIPTIVE_IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,128}")
DESCRIPTIVE_IDENTIFIER_OPERATIONS = frozenset(
    {"descriptive_user_info", "descriptive_partial_grades"}
)
DESCRIPTIVE_PARTIAL_GRADES_BODY = b"{}"
DESCRIPTIVE_MAX_SUBJECTS = 1024
DESCRIPTIVE_MAX_USERS = 8192
DESCRIPTIVE_MAX_NAME_LENGTH = 1024
GRADE_PREDICTED_ANNUAL_HEADER = "Przewidywana ocena roczna"
GRADE_PREDICTED_PERIOD_HEADERS = MappingProxyType(
    {
        "Przewidywana ocena śródroczna z pierwszego okresu": 1,
        "Przewidywana ocena śródroczna z drugiego okresu": 2,
    }
)
GRADE_PUBLICATION_DATE_LABEL = "opublikowano:"
GRADE_PUBLICATION_TEACHER_LABEL = "nauczyciel:"
GRADE_PUBLICATION_PERIOD_LABELS = MappingProxyType(
    {
        "pierwszy okres": 1,
        "pierwszego okresu": 1,
        "I okres": 1,
        "drugi okres": 2,
        "drugiego okresu": 2,
        "II okres": 2,
    }
)

ATTENDANCE_VIEW_FORMS = MappingProxyType(
    {
        "all": ("zmiany_logowanie_wszystkie", ""),
        "week": ("zmiany_logowanie_tydzien", "zmiany_logowanie_tydzien"),
        "last_login": ("zmiany_logowanie", "zmiany_logowanie"),
    }
)
ATTENDANCE_SEMESTER_LABELS = MappingProxyType(
    {
        "i okres": 1,
        "ii okres": 2,
        "pierwszy okres": 1,
        "drugi okres": 2,
        "i semestr": 1,
        "ii semestr": 2,
        "okres 1": 1,
        "okres 2": 2,
    }
)
ATTENDANCE_EMPTY_MARKERS = frozenset({"", "-", "Brak nieobecności"})
# Fixed unlabelled tooltip lines Librus appends to an attendance entry, and the
# metadata pair each becomes. Observed live on 2026-11-06 on two logins: an
# absence excused through the e-Usprawiedliwienia module.
ATTENDANCE_TOOLTIP_NOTICES = MappingProxyType(
    {
        "Usprawiedliwienie dodane za pomocą modułu e-Usprawiedliwienia": (
            "Usprawiedliwienie",
            "dodane za pomocą modułu e-Usprawiedliwienia",
        )
    }
)
ATTENDANCE_MAX_RECORDS = 2048
ATTENDANCE_MAX_WINDOW_DAYS = 371
# Whole-school gateway collections resolve attendance metadata in two requests.
ATTENDANCE_MAX_LESSONS = 4096
ATTENDANCE_MAX_SUBJECTS = 1024
ATTENDANCE_MAX_TYPES = 1024
# Collection recognition and detail retrieval share this central path family.
ATTENDANCE_DETAIL_PATH_PREFIX = "/przegladaj_nb/szczegoly/"
# Recognition only: formative detail links are classified, never requested.
FORMATIVE_DETAIL_PATH_PREFIX = "/przegladaj_oceny/szczegoly/ksztaltujace/"
# Recognition only: behaviour-point detail links are classified, never requested.
BEHAVIOUR_POINTS_DETAIL_PATH_PREFIX = "/przegladaj_oceny/zachowanie_szczegoly/"
# Tooltip labels of a behaviour grade symbol entry (#114, synthetic example).
BEHAVIOUR_GRADE_LABELS = frozenset({"Data wystawienia", "Dodał", "Komentarz"})
# Tooltip labels after a behaviour-point entry's unlabelled first line, as the
# 1.6.2 synthetic entry has them; any other label fails the read (#138).
BEHAVIOUR_POINT_LABELS = frozenset(
    {"Zakres od", "Zakres do", "Data wystawienia", "Dodał", "Komentarz"}
)
# Recognition only: point-grade detail links are classified, never requested.
POINT_GRADE_DETAIL_PATH_PREFIX = "/przegladaj_oceny_punktowe/szczegoly/"
# Why: a grade's stable ID (librus-mcp#88); formative links never yield one.
GRADE_DETAIL_PATH_PREFIX = "/przegladaj_oceny/szczegoly/"
GRADE_DETAIL_TABLE_CLASSES = frozenset({"decorated", "medium", "center"})
GRADE_DETAIL_MAX_FIELDS = 32
# Why: a detail comment is the full text the tooltip cuts at ~100 characters.
GRADE_DETAIL_MAX_VALUE_LENGTH = 16384
GRADE_DETAIL_REQUIRED_LABEL = "Ocena"
GRADE_DETAIL_COMMENT_LABEL = "Komentarz"
FORMATIVE_HEADERS = (
    "przedmiot",
    "ocena kształtująca",
    "kategoria",
    "okres",
    "data",
    "typ",
)
FORMATIVE_TEMPLATE_ID = "000000"
FORMATIVE_MAX_TEXT_LENGTH = 65536
ATTENDANCE_DETAIL_MAX_FIELDS = 32
ATTENDANCE_METADATA_CACHE_SIZE = 256
ATTENDANCE_METADATA_TTL_SECONDS = 3600

# Entries of every cached read of one account, oldest first out.
ACCOUNT_RESULT_CACHE_SIZE = 64

ANNOUNCEMENT_MAX_ITEMS = 256
ANNOUNCEMENT_MAX_FIELD_LENGTH = 1024
ANNOUNCEMENT_MAX_CONTENT_LENGTH = 65536
ANNOUNCEMENT_MAX_TOTAL_TEXT_LENGTH = 262144

# School-year archive (/archiwum): labels as rendered upstream, including the
# absence spellings. Matching is case-insensitive and exact otherwise.
ARCHIVE_TABLE_CLASSES = frozenset({"decorated"})
ARCHIVE_ACHIEVEMENT_TABLE_CLASSES = frozenset({"decorated", "big", "center"})
ARCHIVE_YEAR_PATTERN = (
    r"Klasa: (?P<class_name>\S(?:.*\S)?) Rok: (?P<first>[0-9]{4})/(?P<second>[0-9]{4})"
)
ARCHIVE_PERIOD_LABELS = ("okres 1", "okres 2", "koniec roku")
ARCHIVE_BEHAVIOUR_HEADING = "zachowanie"
ARCHIVE_ABSENCES_HEADING = "nieobecności"
ARCHIVE_ABSENCE_LABELS = MappingProxyType(
    {
        "nieusprawiedlione": "unexcused",
        "usprawiedlione": "excused",
        "spóźnienia": "late",
    }
)
ARCHIVE_ACHIEVEMENT_HEADERS = ("data", "klasa", "kategoria", "osiągnięcie")
ARCHIVE_YEAR_HEADER_TAGS = frozenset({"span", "b"})
ARCHIVE_MAX_YEARS = 16
ARCHIVE_MAX_SUBJECTS = 128
ARCHIVE_MAX_DESCRIPTIVE = 32
ARCHIVE_MAX_ACHIEVEMENTS = 256
ARCHIVE_MAX_TEXT_LENGTH = 65536
ARCHIVE_MAX_TOTAL_TEXT_LENGTH = 262144
ARCHIVE_MAX_YEAR_HEADER_LENGTH = 1024 + len("Klasa:  Rok: 0000/0000")
ARCHIVE_EMPTY_TITLE = "brak danych"
ARCHIVE_EMPTY_BOX_CLASSES = frozenset({"warning-box", "information", "medium"})
ANNOUNCEMENT_TABLE_CLASSES = frozenset(
    {"decorated", "big", "center", "printable", "margin-top"}
)
ANNOUNCEMENT_LABELS = MappingProxyType(
    {
        "dodał": "author",
        "autor": "author",
        "data publikacji": "date_text",
        "data": "date_text",
        "treść": "content",
    }
)
ANNOUNCEMENT_EMPTY_CLASSES = frozenset(
    {"container", "border-red", "resizeable", "center"}
)
# "Aktualnie brak ogłoszeń" reported in #120 on two accounts.
ANNOUNCEMENT_EMPTY_MARKERS = frozenset(
    {"brak ogłoszeń", "nie ma ogłoszeń", "aktualnie brak ogłoszeń"}
)
TIMETABLE_MAX_PERIODS = 32
TIMETABLE_MAX_LESSONS_PER_SLOT = 16
TIMETABLE_MAX_CHANGES_PER_SLOT = 16
TIMETABLE_WEEK_FIELD = "tydzien"
TIMETABLE_DATE_ATTRIBUTE = "data-date"
TIMETABLE_START_ATTRIBUTE = "data-time_from"
TIMETABLE_END_ATTRIBUTE = "data-time_to"

SCHOOL_MAX_ITEMS = 2048
CHECKPOINT_TIMEOUT_SECONDS = 5.0
CHECKPOINT_MAX_TIMEOUT_SECONDS = 30.0
SCHEDULE_RESPONSE_VERSION = 1
SCHEDULE_MAX_EVENTS = 1024
# Every Synergia page carries the counter menu. The information page is
# readable by student and parent logins alike; the student landing route
# (/uczen/index) answers parent logins with 403 and is not used.
NOTIFICATION_COUNTS_ENDPOINT = "student_information"
NOTIFICATION_MAX_MENU_ITEMS = 64
NOTIFICATION_MAX_COUNT = 1000000
NOTIFICATION_DESTINATIONS = MappingProxyType(
    {
        "/przegladaj_oceny/uczen": "grades",
        "/przegladaj_nb/uczen": "attendance",
        "/wiadomosci": "messages",
        "/wiadomosci3": "messages",
        "/ogloszenia": "announcements",
        "/terminarz": "agenda",
        "/moje_zadania": "homework",
    }
)
SCHEDULE_EVENT_HEADERS = ("lp.", "czas dodania", "rodzaj zdarzenia", "dane")
SCHEDULE_EMPTY_LABEL = "Brak zdarzeń"
SCHOOL_MAX_CONTENT_LENGTH = 65536
SCHOOL_MAX_TOTAL_TEXT_LENGTH = 262144
SCHOOL_MAX_DETAIL_FIELDS = 64
SCHOOL_MAX_FIELD_LENGTH = 1024
SCHOOL_MAX_TOOLTIP_LENGTH = 8192
# Tooltips carry one line per <br>; a long description can span dozens.
SCHOOL_MAX_TOOLTIP_LINES = 256
# Observed agenda tooltip labels. Lines after "Opis" continue the description
# until the next label, so numbered description lines never become fields.
AGENDA_TOOLTIP_LABELS = frozenset({"Nauczyciel", "Opis", "Data dodania"})
AGENDA_DESCRIPTION_LABEL = "Opis"
HOMEWORK_MAX_COLUMNS = 32
# Observed header labels. Date columns span two cells: a date and its weekday.
HOMEWORK_COLUMNS = MappingProxyType(
    {
        "Przedmiot": "subject",
        "Nauczyciel": "teacher",
        "Temat": "topic",
        "Kategoria": "category",
        "Data zadania": "assigned",
        "Termin wykonania": "due",
        "Status przesyłania rozwiązania": "submission_status",
        "Opcje": "options",
    }
)
HOMEWORK_DONE_PATTERN = (
    r"Zadanie oznaczono jako wykonane \(([0-9]{4}-[0-9]{2}-[0-9]{2}), "
    r"([0-9]{2}:[0-9]{2})\)"
)
HOMEWORK_MARK_DONE_HANDLER = (
    r"\s*showConfirmQuestion\(\s*[0-9]{1,64}\s*,\s*[0-9]{1,64}\s*\);?\s*"
)
WEEKDAY_LABELS = ("pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "ndz.")
# Accepted labels per weekday (Monday first) after a civil date. Grade
# tooltips also use the short Sunday display label.
CIVIL_DATE_WEEKDAY_LABELS: tuple[tuple[str, ...], ...] = (
    *((label,) for label in WEEKDAY_LABELS[:-1]),
    (WEEKDAY_LABELS[-1], "nd."),
)
# Observed page-level notices shown instead of the requested content.
PAGE_NOTICES = MappingProxyType(
    {
        (
            "Ten moduł nie jest dostępny w wykorzystywanym przez szkołę wariancie "
            "rozwiązania LIBRUS Synergia."
        ): ErrorKind.MODULE_UNAVAILABLE,
        "Ten widok został wyłączony przez administratora szkoły.": (
            ErrorKind.VIEW_DISABLED
        ),
        "Wybrano nieprawidłowy zakres daty.": ErrorKind.INVALID_INPUT,
        # Observed on the school-year archive (2026-11-20) while Synergia fills
        # it with the previous year; the page has no archive tables until then.
        (
            "Opcja chwilowo niedostępna. Aktualnie trwa proces zasilania archiwum "
            "danymi z poprzedniego roku szkolnego. Po zakończeniu procesu "
            "zasilania opcja zostanie ponownie udostępniona."
        ): ErrorKind.TEMPORARILY_UNAVAILABLE,
    }
)
MODULE_UNAVAILABLE_PATH = "/modul_niedostepny"
# Distinct field and rule pairs a wire validation failure names.
WIRE_FAILURE_GROUPS = 5
CLASS_FREE_DAYS_MAX_RECORDS = 4096
# e-Justifications list (`/eusprawiedliwienia`, structure observed on two
# parent logins on 2026-11-13). The list table's classes, its seven header
# cells in page order (`td`, not `th`, in `thead`) and the status words. The
# status words are the filter's options; `odrzucone` has not been seen on an
# entry. A decided entry adds " (" + the deciding person's name + ")".
JUSTIFICATION_TABLE_CLASSES = frozenset({"decorated", "stretch", "center"})
JUSTIFICATION_HEADERS = (
    "Załącznik",
    "Okres usprawiedliwienia",
    "Liczba usprawiedliwionych nieobecności",
    "Treść",
    "Powiadomieni nauczyciele",
    "Data wysłania",
    "Status",
)
JUSTIFICATION_STATUSES = MappingProxyType(
    {"wysłane": "sent", "usprawiedliwione": "justified", "odrzucone": "rejected"}
)
# `Me.Account.GroupId` of the logins that may request the list: 5 on both
# parent logins, 8 on both student logins (one school, 2026-11-13). Opening
# the list on a student login ends its session, so any other or missing group
# is refused before the request.
JUSTIFICATION_ACCOUNT_GROUP = 5
# The filter form's date inputs, filled with the window the list shows.
JUSTIFICATION_WINDOW_FIELDS = ("data_od", "data_do")
JUSTIFICATION_MAX_ITEMS = 512
JUSTIFICATION_MAX_CONTENT_LENGTH = 8192
JUSTIFICATION_MAX_TEACHERS = 64
JUSTIFICATION_MAX_TOTAL_TEXT_LENGTH = 262144
COMPLETED_LESSONS_MAX_WINDOW_DAYS = 371
COMPLETED_LESSONS_MAX_PAGE_COUNT = 1000
COMPLETED_LESSONS_MAX_PAGE_ITEMS = 256
COMPLETED_LESSONS_MAX_BATCH_PAGES = 8
COMPLETED_LESSONS_MAX_BATCH_ITEMS = 256
# Header labels of columns some schools add to the completed-lesson table. Their
# content is not modelled: such a column must be empty in every lesson row.
COMPLETED_LESSONS_OPTIONAL_HEADERS = frozenset({"e-Tablica"})
COMPLETED_LESSONS_COLUMNS = 7
AGENDA_DETAIL_PATH_PREFIX = "/terminarz/szczegoly/"
# Recognition only: closure details are not ordinary agenda-detail references.
AGENDA_CLOSURE_DETAIL_PATH_PREFIX = "/terminarz/szczegoly_wolne/"
HOMEWORK_DETAIL_PATH_PREFIX = "/moje_zadania/podglad/"
MESSAGE_MAX_PAGE_COUNT = 1000
MESSAGE_MAX_PAGE_ITEMS = 50
MESSAGE_MAX_BATCH_PAGES = 8
MESSAGE_MAX_BATCH_ITEMS = 256
MESSAGE_MAX_CURSOR_IDS = 2000
MESSAGE_MAX_FIELD_LENGTH = 4096
MESSAGE_MAX_TOTAL_TEXT_LENGTH = 262144
MESSAGE_EMPTY_TEXT = "Brak wiadomości"
MESSAGE_INFORMATION_NOTICES = frozenset(
    {
        "Korzystasz ze starej wersji modułu Wiadomości, która nie jest już rozwijana "
        "i nie zawiera wszystkich dostępnych funkcji. Przejdź do ustawień i włącz "
        "opcję: Używaj nowego systemu wiadomości."
    }
)
MESSAGE_HEADER_LABELS = MappingProxyType(
    {MessageFolder.RECEIVED: "Nadawca", MessageFolder.SENT: "Adresat"}
)
MESSAGE_PAGE_FIELDS = frozenset({"numer_strony105", "porcjowanie_pojemnik105"})
# Reference and attachment paths are inert data, never arbitrary fetched URLs.
MESSAGE_REFERENCE_PREFIXES = MappingProxyType(
    {MessageFolder.RECEIVED: "/wiadomosci/1/5/", MessageFolder.SENT: "/wiadomosci/1/6/"}
)
MESSAGE_ATTACHMENT_PATH_PREFIX = "/wiadomosci/pobierz_zalacznik/"
MESSAGE_MAX_CONTENT_LENGTH = 65536
MESSAGE_MAX_ATTACHMENTS = 20
MESSAGE_MAX_RECIPIENT_RECEIPTS = 256
MESSAGE_MAX_RECEIPT_TEXT_LENGTH = 131072
SEND_MAX_RECIPIENTS = 50
SEND_MAX_SUBJECT_CHARACTERS = 200
SEND_MAX_BODY_CHARACTERS = 15000
SEND_MAX_REQUEST_BYTES = 64 * 1024
SEND_ACCEPTED_TEXT = "Wiadomość została wysłana."
SEND_REJECTED_TEXT = "Wiadomość nie została wysłana."
MODERN_DIRECTORY_TYPE_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9]{0,63}")
MODERN_HANDOFF_PATTERN = re.compile(
    r"/(?P<namespace>pobierz[0-9]{1,3})/MultiDomainLogon/token/(?P<token>[A-Za-z0-9]{32,256})/login/(?P<login>[A-Za-z0-9_=+-]{1,512})/target/L25vd3k/from/c3luZXJnaWE"
)
MODERN_TERMINAL_PATHS = frozenset({"/nowy", "/nowy/"})
MODERN_DIRECTORY_QUERIES = MappingProxyType(
    {
        "modern_recipient_types": (("includeClass", "true"),),
        "modern_recipients": (("receiverType", "parentsCouncil"),),
    }
)
MODERN_RECIPIENT_OPERATIONS = MappingProxyType(
    {
        **{
            name: "modern_recipients"
            for name in (
                "parentsCouncil",
                "students",
                "parents",
                "guardians",
                "parents,guardians",
            )
        },
        **{
            name: "modern_school_recipients"
            for name in (
                "schoolParentsCouncil",
                "teachers",
                "headteachers",
                "pedagogue",
                "admin",
                "secretary",
                "sadmin",
                "tutors",
                "librarian",
                "otherSpecialist",
                "careerAdvisor",
                "speechTherapist",
                "counsellor",
                "specialCounsellor",
                "psychologist",
                "educationalTherapist",
                "sensoryIntegrationTherapist",
                "surdopedagogue",
                "typhlopedagogue",
            )
        },
        "classParents": "modern_class_parents",
    }
)
MODERN_SUPPORTED_ACCOUNT_GROUPS = frozenset({"5", "8", "9"})
MODERN_MAX_CLASSES = 128
MODERN_MAX_RECIPIENTS = 2048
MODERN_MAX_TYPES = 32
MODERN_MAX_LABEL = 1024
MODERN_MAX_TOTAL_TEXT = 128 * 1024


def modern_directory_query(
    identifier: str, *, include_virtual: bool = False
) -> dict[str, str]:
    if type(identifier) is not str or identifier not in MODERN_RECIPIENT_OPERATIONS:
        raise LibrusError(ErrorKind.UNSUPPORTED_CAPABILITY)
    if type(include_virtual) is not bool or (
        include_virtual and identifier not in {"students", "parents,guardians"}
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    expanded = identifier
    if include_virtual:
        expanded += (
            ",virtualStudents"
            if identifier == "students"
            else ",virtualParents,virtualGuardians"
        )
    return {"receiverType": expanded}


def modern_mailbox_query(
    folder: MessageFolder,
    page: int,
    page_size: int,
    *,
    correspondent: str | None = None,
    unread_only: bool = False,
) -> dict[str, str]:
    """Page selection plus the web app's own sender/receiver/unread filters."""
    if (
        not isinstance(folder, MessageFolder)
        or type(page) is not int
        or not 1 <= page <= 1000
        or type(page_size) is not int
        or not 1 <= page_size <= 50
        or type(unread_only) is not bool
        or (unread_only and folder is not MessageFolder.RECEIVED)
        or (
            correspondent is not None
            and (
                type(correspondent) is not str
                or re.fullmatch(r"[0-9]{1,64}", correspondent) is None
            )
        )
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    query = {}
    if correspondent is not None:
        query[MODERN_CORRESPONDENT_FILTERS[folder]] = correspondent
    if unread_only:
        query["unreadOnly"] = "1"
    return query | {"page": str(page), "limit": str(page_size)}


MODERN_MAILBOX_OPERATIONS = frozenset(
    {
        "modern_messages_received",
        "modern_messages_sent",
        "modern_archive_messages_received",
        "modern_archive_messages_sent",
    }
)
MODERN_CORRESPONDENT_FILTERS = MappingProxyType(
    {MessageFolder.RECEIVED: "senderId", MessageFolder.SENT: "receiverId"}
)
# Filters observed in the web app for the current mailbox only.
MODERN_MAILBOX_FILTERS = MappingProxyType(
    {
        "modern_messages_received": frozenset({"senderId", "unreadOnly"}),
        "modern_messages_sent": frozenset({"receiverId"}),
    }
)
MODERN_UNREAD_COUNT_FIELDS = (
    "inbox",
    "notes",
    "alerts",
    "substitutions",
    "absences",
    "justifications",
    "trash",
)
MODERN_MAX_UNREAD_COUNT = 1000000


def validate_modern_query(operation: str, query: Mapping[str, str]) -> None:
    """Allow only fixed bounded directory or ordinary mailbox selections."""
    if not isinstance(query, Mapping) or any(
        type(v) is not str for v in query.values()
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    if operation in MODERN_MAILBOX_OPERATIONS:
        filters = MODERN_MAILBOX_FILTERS.get(operation, frozenset())
        if not {"page", "limit"} <= set(query) <= {"page", "limit"} | filters or any(
            re.fullmatch(r"[1-9][0-9]{0,3}", query[name]) is None
            for name in ("page", "limit")
        ):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        folder = (
            MessageFolder.SENT
            if operation == "modern_messages_sent"
            else MessageFolder.RECEIVED
        )
        unread = query.get("unreadOnly")
        if unread not in (None, "1"):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        modern_mailbox_query(
            folder,
            int(query["page"]),
            int(query["limit"]),
            correspondent=query.get(MODERN_CORRESPONDENT_FILTERS[folder]),
            unread_only=unread == "1",
        )
        return
    allowed = [
        modern_directory_query(name)
        for name, route in MODERN_RECIPIENT_OPERATIONS.items()
        if route == operation
    ]
    if operation == "modern_recipients":
        allowed.extend(
            modern_directory_query(name, include_virtual=True)
            for name in ("students", "parents,guardians")
        )
    if dict(query) not in allowed:
        raise LibrusError(ErrorKind.INVALID_INPUT)


MODERN_REJECTION_CODES = frozenset(
    {"DUPLICATED_RECEIVERS", "THE_RECEIVER_CANNOT_RECEIVE_A_NOTE_COPY"}
)
ATTACHMENT_MAX_BYTES = 50 * 1024 * 1024
ATTACHMENT_CHUNK_BYTES = 64 * 1024
ATTACHMENT_MAX_LOCATION_LENGTH = 2048
ATTACHMENT_KEY_PATTERN = re.compile(r"[A-Za-z0-9_.~-]{1,512}\Z")
ATTACHMENT_REDIRECT_PATH = "/GetFile/{key}"

RECIPIENT_FORM_FIELDS = frozenset(
    {"typAdresata", "poprzednia", "tabZaznaczonych", "czyWirtualneKlasy", "idGrupy"}
)
RECIPIENT_GROUP_TYPE_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,63}\Z")
RECIPIENT_MAX_GROUPS = 32
RECIPIENT_MAX_ITEMS = 2048
RECIPIENT_MAX_LABEL_LENGTH = 1024
RECIPIENT_MAX_TOTAL_TEXT_LENGTH = 131072
RECIPIENT_UNSUPPORTED_TYPES = frozenset({"grupa"})
RECIPIENT_SELECTION_PROMPT = "Wybierz grupę"
RECIPIENT_CLASS_UNAVAILABLE_NOTICE = (
    "Uczeń nie jest przydzielony do klasy. W celu wyjaśnienia sytuacji prosimy "
    "o kontakt ze szkołą"
)


def recipient_form(group_type: str, *, selection_id: str = "0") -> dict[str, str]:
    if (
        type(group_type) is not str
        or RECIPIENT_GROUP_TYPE_PATTERN.fullmatch(group_type) is None
        or type(selection_id) is not str
        or re.fullmatch(r"0|[1-9][0-9]{0,63}", selection_id) is None
        or (selection_id != "0" and group_type != "grupa")
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    return {
        "typAdresata": group_type,
        "poprzednia": "5",
        "tabZaznaczonych": "",
        "czyWirtualneKlasy": "false",
        "idGrupy": selection_id,
    }


def encode_send_form(submission: SendSubmission, account: str) -> bytes:
    """Exact bounded legacy send variant; text is never silently transformed."""
    if (
        not isinstance(submission, SendSubmission)
        or type(submission.recipients) is not tuple
        or not 1 <= len(submission.recipients) <= SEND_MAX_RECIPIENTS
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    for value, limit, whitespace in (
        (submission.subject, SEND_MAX_SUBJECT_CHARACTERS, ""),
        (submission.body, SEND_MAX_BODY_CHARACTERS, "\r\n\t"),
    ):
        if (
            type(value) is not str
            or not 1 <= len(value) <= limit
            or not value.strip()
            or any(
                unicodedata.category(c) in {"Cc", "Cs"} and c not in whitespace
                for c in value
            )
        ):
            raise LibrusError(ErrorKind.INVALID_INPUT)
    seen: set[str] = set()
    fields = [("filtrUzytkownikow", "0"), ("idPojemnika", "")]
    for reference in submission.recipients:
        if (
            not isinstance(reference, RecipientReference)
            or reference.account != account
            or type(reference.identifier) is not str
            or re.fullmatch(r"[0-9]{1,64}", reference.identifier) is None
            or reference.identifier in seen
        ):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        recipient_form(reference.group_type, selection_id=reference.selection_id)
        seen.add(reference.identifier)
        fields.append(("DoKogo", reference.identifier))
    fields.extend(
        (
            ("Rodzaj", "0"),
            ("temat", submission.subject),
            ("tresc", submission.body),
            ("poprzednia", "5"),
            ("fileStorageIdentifier", ""),
            ("wyslij", "Wyślij"),
        )
    )
    payload = urlencode(fields, encoding="utf-8", errors="strict").encode("ascii")
    if len(payload) > SEND_MAX_REQUEST_BYTES:
        raise LibrusError(ErrorKind.INVALID_INPUT)
    return payload


def encode_modern_send(submission: ModernSendSubmission, account: str) -> bytes:
    """Source-informed ordinary school JSON, never OSIN/group/CC/BCC sending."""
    if (
        not isinstance(submission, ModernSendSubmission)
        or type(submission.recipients) is not tuple
        or not 1 <= len(submission.recipients) <= SEND_MAX_RECIPIENTS
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    for value, limit, whitespace in (
        (submission.subject, SEND_MAX_SUBJECT_CHARACTERS, ""),
        (submission.body, SEND_MAX_BODY_CHARACTERS, "\r\n\t"),
    ):
        if (
            type(value) is not str
            or not 1 <= len(value) <= limit
            or not value.strip()
            or any(
                unicodedata.category(c) in {"Cc", "Cs"} and c not in whitespace
                for c in value
            )
        ):
            raise LibrusError(ErrorKind.INVALID_INPUT)
    seen: set[str] = set()
    recipients = []
    for reference in submission.recipients:
        if (
            not isinstance(reference, ModernRecipientReference)
            or reference.account != account
            or type(reference.recipient_type) is not str
            or reference.recipient_type not in MODERN_RECIPIENT_OPERATIONS
            or type(reference.class_label) is not str
            or (
                MODERN_RECIPIENT_OPERATIONS.get(reference.recipient_type)
                == "modern_recipients"
                and not reference.class_label.strip()
            )
            or (
                MODERN_RECIPIENT_OPERATIONS.get(reference.recipient_type)
                != "modern_recipients"
                and reference.class_label != ""
            )
            or len(reference.class_label) > MODERN_MAX_LABEL
        ):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        modern_directory_query(
            reference.recipient_type, include_virtual=reference.include_virtual
        )
        if (
            any(
                type(v) is not str or re.fullmatch(r"[0-9]{1,64}", v) is None
                for v in (reference.account_id, reference.user_id)
            )
            or reference.account_id in seen
        ):
            raise LibrusError(ErrorKind.INVALID_INPUT)
        seen.add(reference.account_id)
        recipients.append({"accountId": reference.account_id})
    payload = json.dumps(
        {
            "receivers": {"schoolReceivers": recipients},
            "topic": base64.b64encode(submission.subject.encode()).decode("ascii"),
            # The modern reader inserts decoded content as sanitized HTML.
            # Preserve plain-text literals instead of letting tags disappear.
            "content": base64.b64encode(
                escape(submission.body, quote=False).encode()
            ).decode("ascii"),
            "storageId": None,
            "category": "normal",
        },
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")
    if len(payload) > SEND_MAX_REQUEST_BYTES:
        raise LibrusError(ErrorKind.INVALID_INPUT)
    return payload


def message_page_form(folder: MessageFolder, page: int) -> dict[str, str]:
    if (
        not isinstance(folder, MessageFolder)
        or type(page) is not int
        or not 0 <= page < MESSAGE_MAX_PAGE_COUNT
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    return {"numer_strony105": str(page), "porcjowanie_pojemnik105": "105"}


def grade_view_form(view: GradeView) -> dict[str, str]:
    """The grade page's view selector; selecting a view changes upstream state."""
    if not isinstance(view, GradeView):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    return {GRADE_VIEW_FIELDS[view.value]: "1"}


def attendance_view_form(view: AttendanceView) -> dict[str, str]:
    if not isinstance(view, AttendanceView):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    key, value = ATTENDANCE_VIEW_FORMS[view.value]
    return {key: value}


def agenda_form(year: int, month: int) -> dict[str, str]:
    if (
        type(year) is not int
        or type(month) is not int
        or not (2001 <= year <= 2100 and 1 <= month <= 12)
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    return {"rok": str(year), "miesiac": f"{month:02d}"}


def _one_month_after(day: date) -> date:
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def homework_form(start: date, end: date) -> dict[str, str]:
    """The upstream form accepts at most one calendar month per selection."""
    if (
        type(start) is not date
        or type(end) is not date
        or start.year > 9998
        or not start <= end <= _one_month_after(start)
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    return {
        "dataOd": start.isoformat(),
        "dataDo": end.isoformat(),
        "przedmiot": "-1",
        "status": "-1",
    }


def homework_range_forms(request: HomeworkRangeRequest) -> tuple[dict[str, str], ...]:
    """Plan disjoint inclusive windows before login; never silently clip a range."""
    if (
        not isinstance(request, HomeworkRangeRequest)
        or type(request.start) is not date
        or type(request.end) is not date
        or request.start.year > 9998
        or request.end.year > 9998
        or not 0 <= (request.end - request.start).days <= 370
        or type(request.max_windows) is not int
        or not 1 <= request.max_windows <= 13
        or type(request.max_items) is not int
        or not 1 <= request.max_items <= 4096
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    forms: list[dict[str, str]] = []
    start = request.start
    while start <= request.end:
        if len(forms) == request.max_windows:
            raise LibrusError(ErrorKind.LIMIT)
        end = min(request.end, _one_month_after(start))
        forms.append(homework_form(start, end))
        start = end + timedelta(days=1)
    return tuple(forms)


def timetable_form(monday: date) -> dict[str, str]:
    """Central fixed week-selection wire form; no arbitrary date/form input."""
    if type(monday) is not date or monday.weekday() != 0 or monday > date(9999, 12, 25):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    sunday = monday + timedelta(days=6)
    return {TIMETABLE_WEEK_FIELD: f"{monday.isoformat()}_{sunday.isoformat()}"}


def completed_lessons_form(start: date, end: date, page: int) -> dict[str, str]:
    if (
        type(start) is not date
        or type(end) is not date
        or not 0 <= (end - start).days < COMPLETED_LESSONS_MAX_WINDOW_DAYS
        or type(page) is not int
        or not 0 <= page < COMPLETED_LESSONS_MAX_PAGE_COUNT
    ):
        raise LibrusError(ErrorKind.INVALID_INPUT)
    return {
        "data1": start.isoformat(),
        "data2": end.isoformat(),
        "filtruj_id_przedmiotu": "-1",
        "numer_strony1001": str(page),
        "porcjowanie_pojemnik1001": "1001",
    }


# Field names each view-selection POST may carry; the transport rejects others.
FORM_FIELDS: Mapping[str, frozenset[str]] = MappingProxyType(
    {
        "grades": frozenset(GRADE_VIEW_FIELDS.values()),
        "attendance": frozenset(key for key, _ in ATTENDANCE_VIEW_FORMS.values()),
        "timetable": frozenset({TIMETABLE_WEEK_FIELD}),
        "agenda": frozenset({"rok", "miesiac"}),
        "homework": frozenset({"dataOd", "dataDo", "przedmiot", "status"}),
        "completed_lessons": frozenset(
            {
                "data1",
                "data2",
                "filtruj_id_przedmiotu",
                "numer_strony1001",
                "porcjowanie_pojemnik1001",
            }
        ),
        "messages_received": MESSAGE_PAGE_FIELDS,
        "messages_sent": MESSAGE_PAGE_FIELDS,
        "recipients": RECIPIENT_FORM_FIELDS,
    }
)
FORM_MAX_VALUE_LENGTH = 64


# Source-informed stable type-ID policy, never inferred from names or symbols.
ATTENDANCE_TYPE_KINDS = MappingProxyType(
    {
        "1": "absence",
        "2": "late",
        "3": "excused",
        "4": "exemption",
        "100": "present",
        "1266": "excursion",
        "2022": "contest",
        "2829": "training",
    }
)
# A school's own attendance type names one of the standard types it counts
# as (`StandardType`); public clients map them this way (librus-mcp#136).
ATTENDANCE_STANDARD_TYPE_KINDS = MappingProxyType(
    {
        "1": "absence",
        "2": "late",
        "3": "excused",
        "4": "exemption",
        "100": "present",
    }
)


class _ValidatedConfig(BaseModel):
    model_config = ConfigDict(
        frozen=True, strict=True, extra="forbid", hide_input_in_errors=True
    )

    def __init__(self, **data: Any) -> None:
        failed = False
        try:
            super().__init__(**data)
        except ValidationError:
            failed = True
        # Raise outside the handler so the raw validation error is not chained.
        if failed:
            raise LibrusError(ErrorKind.INVALID_INPUT)


PositiveCount = Annotated[int, Field(gt=0)]
QueueCount = Annotated[int, Field(ge=0)]
PositiveFinite = Annotated[float, Field(gt=0, allow_inf_nan=False)]


class TransportLimits(_ValidatedConfig):
    """Per-request bounds used by the local transport evaluation.

    These do not implement service-wide scheduling or operation budgets. Those
    are required before enabling any supported upstream operation.
    """

    response_max_bytes: PositiveCount = 4 * 1024 * 1024
    request_timeout_seconds: PositiveFinite = 30.0
    connect_timeout_seconds: PositiveFinite = 10.0
    max_redirects: PositiveCount = 10
    max_cookies: PositiveCount = 128
    parse_max_bytes: PositiveCount = 256 * 1024
    cooldown_seconds: PositiveFinite = 60.0
    attachment_idle_timeout_seconds: PositiveFinite = 15.0

    @model_validator(mode="after")
    def validate_deadlines(self) -> Self:
        if self.connect_timeout_seconds > self.request_timeout_seconds:
            raise ValueError("Connect timeout exceeds request timeout")
        return self


class SchedulerLimits(_ValidatedConfig):
    """Bounded service-local traffic policy, not Librus-approved quotas.

    Queue limits count waiting requests, separately from active requests. Rate
    tokens count every admitted attempt, including future auth/redirect/retry
    requests. Parent and student logins each occupy their own account slot.
    A shared twenty-token burst accommodates two concurrent cold-login chains;
    refill at ten tokens/second bounds sustained traffic across all accounts.
    One active request per account keeps each login's session state sequential.
    """

    requests_per_second: PositiveFinite = 10.0
    burst: PositiveCount = 20
    active_requests: PositiveCount = 4
    active_requests_per_account: PositiveCount = 1
    queued_requests: QueueCount = 32
    queued_requests_per_account: QueueCount = 8
    accounts: PositiveCount = 16
    operations: PositiveCount = 32
    operations_per_account: PositiveCount = 8

    @model_validator(mode="after")
    def validate_account_limits(self) -> Self:
        if self.active_requests_per_account > self.active_requests:
            raise ValueError("Account concurrency exceeds global concurrency")
        if self.queued_requests_per_account > self.queued_requests:
            raise ValueError("Account queue exceeds global queue")
        if self.operations_per_account > self.operations:
            raise ValueError("Account operation bound exceeds global bound")
        return self


class OperationLimits(_ValidatedConfig):
    """Whole-operation request/deadline bounds, including scheduler queue wait."""

    max_requests: PositiveCount = 32
    timeout_seconds: PositiveFinite = 120.0
    max_response_bytes: PositiveCount = 4 * 1024 * 1024


class AccountCredentials(_ValidatedConfig):
    """Explicit login secrets and optional independent identity expectations."""

    login: SecretStr = Field(repr=False)
    password: SecretStr = Field(repr=False)
    expected_owner_id: str | None = Field(default=None, repr=False)
    expected_student_id: str | None = Field(default=None, repr=False)

    def __init__(
        self,
        *,
        login: str | SecretStr,
        password: str | SecretStr,
        expected_owner_id: str | None = None,
        expected_student_id: str | None = None,
    ) -> None:
        super().__init__(
            login=login,
            password=password,
            expected_owner_id=expected_owner_id,
            expected_student_id=expected_student_id,
        )

    @model_validator(mode="after")
    def validate_account(self) -> Self:
        if not 1 <= len(self.login.get_secret_value()) <= 256:
            raise ValueError("Invalid login length")
        if not 1 <= len(self.password.get_secret_value()) <= 1024:
            raise ValueError("Invalid password length")
        for value in (self.expected_owner_id, self.expected_student_id):
            if value is not None and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
                raise ValueError("Invalid expected identity")
        return self


DEFAULT_OPERATION_LIMITS = OperationLimits()


class ConnectionSettings(_ValidatedConfig):
    """Explicit verified TLS/proxy settings; HTTP is allowed only on loopback.

    Origin overrides support local fixture servers, not arbitrary authenticated
    destinations. Redirects must additionally match the fixed route catalogue.
    """

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
        hide_input_in_errors=True,
        arbitrary_types_allowed=True,
    )
    synergia_origin: str = UPSTREAM_ORIGINS["synergia"]
    api_origin: str = UPSTREAM_ORIGINS["api"]
    download_origin: str = UPSTREAM_ORIGINS["download"]
    messages_origin: str = UPSTREAM_ORIGINS["messages"]
    proxy_url: SecretStr | None = Field(default=None, repr=False)
    ssl_context: ssl.SSLContext | None = Field(default=None, repr=False)

    @field_validator(
        "synergia_origin", "api_origin", "download_origin", "messages_origin"
    )
    @classmethod
    def validate_origin(cls, value: str, info: ValidationInfo) -> str:
        assert info.field_name is not None
        parsed = urlsplit(value)
        port = parsed.port
        if (
            parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
        ):
            raise ValueError("Only origin URLs are allowed")
        local = parsed.hostname in ("localhost", "127.0.0.1", "::1")
        expected = urlsplit(
            UPSTREAM_ORIGINS[info.field_name.removesuffix("_origin")]
        ).hostname
        official = parsed.hostname == expected
        if not local and not (
            official and parsed.scheme == "https" and port in (None, 443)
        ):
            raise ValueError("Destination is not an approved origin")
        if parsed.scheme not in ("http", "https"):
            raise ValueError("Unsupported URL scheme")
        return value.rstrip("/")

    @model_validator(mode="after")
    def validate_security(self) -> Self:
        context = self.ssl_context
        if context is not None and (
            context.verify_mode != ssl.CERT_REQUIRED
            or not context.check_hostname
            or context.minimum_version < ssl.TLSVersion.TLSv1_2
        ):
            raise ValueError("TLS verification and TLS 1.2 or newer are required")
        if self.proxy_url is not None:
            parsed = urlsplit(self.proxy_url.get_secret_value())
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                raise ValueError("Unsupported explicit proxy")
        return self

    def origin(self, endpoint: Endpoint) -> str:
        return {
            "api": self.api_origin,
            "synergia": self.synergia_origin,
            "download": self.download_origin,
            "messages": self.messages_origin,
        }[endpoint.origin]
