"""Two-section Voxora AI Voice Studio application with fixed-viewport layout."""

from __future__ import annotations

import asyncio
import shutil
import time
from pathlib import Path

import flet as ft

from voxora.components import (
    PlayerBar,
    icon_badge,
    show_ui_notice,
    surface_card,
)
from voxora.config import (
    APP_NAME,
    APP_SUBTITLE,
    APP_VERSION,
    LANGUAGES,
    PROJECT_ROOT,
    SUPPORTED_DOCUMENT_EXTENSIONS,
    TONES,
    VOICES,
)
from voxora.services import (
    ExtractedDocument,
    LocalAudioPlayer,
    TtsService,
    VoiceProfile,
    extract_document_text,
)
from voxora.theme import (
    AppColors,
    AppRadius,
    AppShadows,
    AppSpacing,
    AppTypography,
    build_app_theme,
    input_border_style,
)

MAX_CHARACTERS = 5000
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
LOGO_ASSET = "voxora_logo.jpg"


class VoxoraApp:
    """Two-section desktop TTS studio powered by GapGPT OpenAI-compatible API."""

    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self._tts = TtsService()
        self._player = LocalAudioPlayer()

        self._active_section: str = "text"  # "text" | "document"

        # Text Studio state
        self._selected_language = LANGUAGES[0][1]
        self._selected_tone = TONES[0][0]
        self._selected_voice = VOICES[0][0]
        self._adapt_text = False

        # Document Studio state
        self._pending_doc_path: Path | None = None
        self._extracted_doc: ExtractedDocument | None = None
        self._doc_profile: VoiceProfile | None = None

        # Shared generation & playback state
        self._is_generating = False
        self._current_audio_path: Path | None = None
        self._ticker_running = False

        self._configure_page()

        self._file_picker = ft.FilePicker()
        self.page.services.append(self._file_picker)

        self._init_header_controls()
        self._init_text_studio_controls()
        self._init_document_studio_controls()

        self._player_bar = PlayerBar(
            on_toggle_play=self._on_toggle_play,
            on_download=self._on_download_click,
        )

        self._text_studio_view = self._build_text_studio_view()
        self._document_studio_view = self._build_document_studio_view()
        self._document_studio_view.visible = False

        self._section_tabs_row = ft.Row(
            spacing=10,
            controls=self._build_section_tabs(),
        )

        self._root_container = ft.Container(
            expand=True,
            bgcolor=AppColors.BACKGROUND,
            padding=ft.Padding.symmetric(horizontal=AppSpacing.LG, vertical=14),
            alignment=ft.Alignment.TOP_CENTER,
            content=ft.Container(
                width=1160,
                expand=True,
                content=self._build_page_content(),
            ),
        )

        self.page.on_resize = self._on_resize
        self.page.on_close = self._on_close
        self.page.add(self._root_container)
        self._apply_responsive_padding(self.page.width or 1200)

    def _init_header_controls(self) -> None:
        self._status_dot = ft.Container(
            width=8,
            height=8,
            border_radius=ft.BorderRadius.all(AppRadius.PILL),
            bgcolor=AppColors.SUCCESS,
            shadow=[
                ft.BoxShadow(
                    blur_radius=8,
                    spread_radius=1,
                    color=ft.Colors.with_opacity(0.55, AppColors.SUCCESS),
                )
            ],
        )
        self._status_label = ft.Text(
            "AI Agent Ready",
            size=AppTypography.CAPTION,
            weight=ft.FontWeight.W_600,
            color=AppColors.TEXT_PRIMARY,
        )

    def _init_text_studio_controls(self) -> None:
        self._char_counter = ft.Text(
            f"0 / {MAX_CHARACTERS:,} characters",
            size=AppTypography.CAPTION,
            color=AppColors.TEXT_SECONDARY,
        )

        self._text_field = ft.TextField(
            multiline=True,
            fit_parent_size=True,
            expand=True,
            text_vertical_align=ft.VerticalAlignment.START,
            hint_text="Enter or paste your text here...",
            hint_style=ft.TextStyle(color=AppColors.TEXT_MUTED, size=AppTypography.BODY),
            text_style=ft.TextStyle(
                color=AppColors.TEXT_PRIMARY,
                size=AppTypography.BODY,
                height=1.55,
            ),
            cursor_color=AppColors.PRIMARY_PURPLE,
            selection_color=ft.Colors.with_opacity(0.3, AppColors.PRIMARY_PURPLE),
            filled=True,
            fill_color=AppColors.INPUT_BG,
            border=input_border_style(AppRadius.MD),
            content_padding=ft.Padding.all(AppSpacing.MD),
            on_change=self._on_text_change,
        )

        self._adapt_switch = ft.Switch(
            value=False,
            active_color=AppColors.PRIMARY_PURPLE,
            active_track_color=AppColors.PURPLE_SOFT,
            inactive_thumb_color=AppColors.TEXT_SECONDARY,
            inactive_track_color=AppColors.ELEVATED,
            on_change=self._on_adapt_toggle,
        )

        self._language_dropdown = ft.Dropdown(
            value=self._selected_language,
            options=[ft.DropdownOption(key=val, text=label) for label, val in LANGUAGES],
            expand=True,
            filled=True,
            fill_color=AppColors.INPUT_BG,
            bgcolor=AppColors.ELEVATED,
            color=AppColors.TEXT_PRIMARY,
            text_size=AppTypography.BODY,
            border=input_border_style(AppRadius.MD),
            content_padding=ft.Padding.symmetric(horizontal=14, vertical=10),
            leading_icon=ft.Icons.LANGUAGE_ROUNDED,
            on_select=self._on_language_change,
        )

        self._voice_dropdown = ft.Dropdown(
            value=self._selected_voice,
            options=[ft.DropdownOption(key=vid, text=label) for vid, label in VOICES],
            expand=True,
            filled=True,
            fill_color=AppColors.INPUT_BG,
            bgcolor=AppColors.ELEVATED,
            color=AppColors.TEXT_PRIMARY,
            text_size=AppTypography.BODY,
            border=input_border_style(AppRadius.MD),
            content_padding=ft.Padding.symmetric(horizontal=14, vertical=10),
            leading_icon=ft.Icons.RECORD_VOICE_OVER_ROUNDED,
            on_select=self._on_voice_change,
        )

        self._tone_hint = ft.Text(
            dict(TONES)[self._selected_tone],
            size=AppTypography.MICRO,
            color=AppColors.TEXT_SECONDARY,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self._tone_grid = ft.ResponsiveRow(
            spacing=8,
            run_spacing=8,
            controls=self._build_tone_chips(),
        )

        self._generate_icon = ft.Icon(
            ft.Icons.AUTO_AWESOME,
            color=AppColors.TEXT_PRIMARY,
            size=18,
        )
        self._generate_spinner = ft.ProgressRing(
            width=18,
            height=18,
            stroke_width=2.2,
            color=AppColors.TEXT_PRIMARY,
            visible=False,
        )
        self._generate_text = ft.Text(
            "Generate Audio",
            color=AppColors.TEXT_PRIMARY,
            size=AppTypography.BODY,
            weight=ft.FontWeight.W_600,
        )
        self._generate_button = self._build_primary_cta(
            icon=self._generate_icon,
            spinner=self._generate_spinner,
            label=self._generate_text,
            on_click=self._on_generate_click,
            height=46,
        )

    def _init_document_studio_controls(self) -> None:
        self._doc_pick_button = ft.Container(
            height=36,
            padding=ft.Padding.symmetric(horizontal=14),
            border_radius=ft.BorderRadius.all(AppRadius.SM),
            bgcolor=AppColors.PURPLE_SOFT,
            border=ft.Border.all(
                1, ft.Colors.with_opacity(0.45, AppColors.PRIMARY_PURPLE)
            ),
            ink=True,
            on_click=self._on_pick_document_click,
            content=ft.Row(
                spacing=7,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.UPLOAD_FILE_ROUNDED,
                        size=16,
                        color=AppColors.SECONDARY_PURPLE,
                    ),
                    ft.Text(
                        "Select PDF / Word / TXT",
                        size=AppTypography.CAPTION,
                        weight=ft.FontWeight.W_600,
                        color=AppColors.TEXT_PRIMARY,
                    ),
                ],
            ),
        )

        # Step 1 confirmation strip (always keeps fixed height so layout never jumps)
        self._doc_selected_filename = ft.Text(
            "No file selected yet",
            size=AppTypography.CAPTION,
            weight=ft.FontWeight.W_600,
            color=AppColors.TEXT_SECONDARY,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self._doc_selected_meta = ft.Text(
            "Choose a .pdf, .docx, .doc, or .txt file to begin",
            size=AppTypography.MICRO,
            color=AppColors.TEXT_MUTED,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self._doc_extract_spinner = ft.ProgressRing(
            width=15,
            height=15,
            stroke_width=2.0,
            color=AppColors.TEXT_PRIMARY,
            visible=False,
        )
        self._doc_extract_icon = ft.Icon(
            ft.Icons.CHECK_CIRCLE_OUTLINE_ROUNDED,
            size=16,
            color=AppColors.TEXT_PRIMARY,
        )
        self._doc_extract_btn_text = ft.Text(
            "Confirm & Extract Text",
            size=AppTypography.CAPTION,
            weight=ft.FontWeight.W_600,
            color=AppColors.TEXT_PRIMARY,
        )
        self._doc_extract_confirm_btn = ft.Container(
            height=34,
            padding=ft.Padding.symmetric(horizontal=12),
            border_radius=ft.BorderRadius.all(AppRadius.SM),
            gradient=ft.LinearGradient(
                begin=ft.Alignment.CENTER_LEFT,
                end=ft.Alignment.CENTER_RIGHT,
                colors=[AppColors.PRIMARY_PURPLE, AppColors.PRIMARY_PURPLE_DARK],
            ),
            border=ft.Border.all(
                1, ft.Colors.with_opacity(0.45, AppColors.SECONDARY_PURPLE)
            ),
            opacity=0.4,
            ink=True,
            on_click=self._on_confirm_extract_click,
            content=ft.Row(
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    self._doc_extract_icon,
                    self._doc_extract_spinner,
                    self._doc_extract_btn_text,
                ],
            ),
        )
        self._doc_reset_btn = ft.Container(
            height=34,
            padding=ft.Padding.symmetric(horizontal=10),
            border_radius=ft.BorderRadius.all(AppRadius.SM),
            bgcolor=AppColors.CARD,
            border=ft.Border.all(1, AppColors.BORDER),
            visible=False,
            ink=True,
            on_click=self._on_reset_document_click,
            content=ft.Row(
                spacing=4,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.CLOSE_ROUNDED, size=14, color=AppColors.TEXT_SECONDARY),
                    ft.Text(
                        "Clear",
                        size=AppTypography.CAPTION,
                        weight=ft.FontWeight.W_500,
                        color=AppColors.TEXT_SECONDARY,
                    ),
                ],
            ),
        )
        self._doc_confirm_box = ft.Container(
            padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            border_radius=ft.BorderRadius.all(AppRadius.MD),
            bgcolor=AppColors.ELEVATED,
            border=ft.Border.all(1, AppColors.BORDER),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=10,
                controls=[
                    ft.Row(
                        spacing=10,
                        expand=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            icon_badge(ft.Icons.INSERT_DRIVE_FILE_ROUNDED, size=32, icon_size=16),
                            ft.Column(
                                spacing=1,
                                expand=True,
                                controls=[
                                    self._doc_selected_filename,
                                    self._doc_selected_meta,
                                ],
                            ),
                        ],
                    ),
                    ft.Row(
                        spacing=8,
                        tight=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[self._doc_extract_confirm_btn, self._doc_reset_btn],
                    ),
                ],
            ),
        )

        # Step 2: Extracted full text display (internally scrollable, fills remaining card height)
        self._doc_stats_label = ft.Text(
            "Awaiting document extraction",
            size=AppTypography.MICRO,
            color=AppColors.TEXT_SECONDARY,
        )
        self._doc_extracted_field = ft.TextField(
            multiline=True,
            read_only=True,
            fit_parent_size=True,
            expand=True,
            text_vertical_align=ft.VerticalAlignment.START,
            hint_text="Extracted text from your PDF, Word, or TXT file will appear here after you confirm...",
            hint_style=ft.TextStyle(color=AppColors.TEXT_MUTED, size=AppTypography.BODY),
            text_style=ft.TextStyle(
                color=AppColors.TEXT_PRIMARY,
                size=AppTypography.BODY,
                height=1.55,
            ),
            filled=True,
            fill_color=AppColors.INPUT_BG,
            border=input_border_style(AppRadius.MD),
            content_padding=ft.Padding.all(AppSpacing.MD),
        )

        # Step 2b & Step 3: AI-selected Language, Tone & Voice + Final Confirm button (fixed layout below text)
        self._doc_lang_value = ft.Text(
            "—",
            size=AppTypography.CAPTION,
            weight=ft.FontWeight.W_600,
            color=AppColors.TEXT_MUTED,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self._doc_tone_value = ft.Text(
            "—",
            size=AppTypography.CAPTION,
            weight=ft.FontWeight.W_600,
            color=AppColors.TEXT_MUTED,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self._doc_voice_value = ft.Text(
            "—",
            size=AppTypography.CAPTION,
            weight=ft.FontWeight.W_600,
            color=AppColors.TEXT_MUTED,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self._doc_reason_text = ft.Text(
            "AI will automatically choose language, tone, and voice after text extraction.",
            size=AppTypography.MICRO,
            color=AppColors.TEXT_MUTED,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )

        self._doc_generate_icon = ft.Icon(
            ft.Icons.RECORD_VOICE_OVER_ROUNDED,
            color=AppColors.TEXT_PRIMARY,
            size=18,
        )
        self._doc_generate_spinner = ft.ProgressRing(
            width=18,
            height=18,
            stroke_width=2.2,
            color=AppColors.TEXT_PRIMARY,
            visible=False,
        )
        self._doc_generate_btn_text = ft.Text(
            "Confirm & Generate Voice",
            color=AppColors.TEXT_PRIMARY,
            size=AppTypography.BODY,
            weight=ft.FontWeight.W_600,
        )
        self._doc_generate_confirm_btn = self._build_primary_cta(
            icon=self._doc_generate_icon,
            spinner=self._doc_generate_spinner,
            label=self._doc_generate_btn_text,
            on_click=self._on_confirm_generate_doc_click,
            height=44,
        )
        self._doc_generate_confirm_btn.opacity = 0.4

        self._doc_profile_panel = ft.Container(
            padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            border_radius=ft.BorderRadius.all(AppRadius.MD),
            bgcolor=AppColors.ELEVATED,
            border=ft.Border.all(1, AppColors.BORDER),
            content=ft.Column(
                spacing=8,
                controls=[
                    ft.Row(
                        spacing=8,
                        controls=[
                            self._build_profile_metric_box(
                                "Language", ft.Icons.LANGUAGE_ROUNDED, self._doc_lang_value
                            ),
                            self._build_profile_metric_box(
                                "Selected Tone", ft.Icons.TUNE_ROUNDED, self._doc_tone_value
                            ),
                            self._build_profile_metric_box(
                                "Selected Voice",
                                ft.Icons.GRAPHIC_EQ_ROUNDED,
                                self._doc_voice_value,
                            ),
                        ],
                    ),
                    self._doc_reason_text,
                    ft.Row(controls=[self._doc_generate_confirm_btn]),
                ],
            ),
        )

    @staticmethod
    def _build_primary_cta(
        icon: ft.Control,
        spinner: ft.Control,
        label: ft.Control,
        on_click: object,
        height: int = 46,
    ) -> ft.Container:
        return ft.Container(
            height=height,
            expand=True,
            ink=True,
            on_click=on_click,
            border_radius=ft.BorderRadius.all(AppRadius.MD),
            padding=ft.Padding.symmetric(horizontal=22),
            alignment=ft.Alignment.CENTER,
            gradient=ft.LinearGradient(
                begin=ft.Alignment.CENTER_LEFT,
                end=ft.Alignment.CENTER_RIGHT,
                colors=[AppColors.PRIMARY_PURPLE, AppColors.PRIMARY_PURPLE_DARK],
            ),
            border=ft.Border.all(
                1, ft.Colors.with_opacity(0.45, AppColors.SECONDARY_PURPLE)
            ),
            shadow=AppShadows.purple_glow(0.32, 20),
            content=ft.Row(
                spacing=10,
                alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[icon, spinner, label],
            ),
        )

    @staticmethod
    def _build_profile_metric_box(
        label: str, icon: object, value_control: ft.Text
    ) -> ft.Control:
        return ft.Container(
            expand=True,
            padding=ft.Padding.symmetric(horizontal=10, vertical=7),
            border_radius=ft.BorderRadius.all(AppRadius.SM),
            bgcolor=AppColors.INPUT_BG,
            border=ft.Border.all(1, AppColors.BORDER),
            content=ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(icon, size=16, color=AppColors.SECONDARY_PURPLE),
                    ft.Column(
                        spacing=0,
                        expand=True,
                        controls=[
                            ft.Text(
                                label,
                                size=10,
                                color=AppColors.TEXT_SECONDARY,
                            ),
                            value_control,
                        ],
                    ),
                ],
            ),
        )

    def _configure_page(self) -> None:
        self.page.title = f"{APP_NAME} – {APP_SUBTITLE}"
        self.page.bgcolor = AppColors.BACKGROUND
        self.page.padding = 0
        self.page.spacing = 0
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.theme = build_app_theme()
        self.page.dark_theme = build_app_theme()
        self.page.window.width = 1180
        self.page.window.height = 820
        self.page.window.min_width = 900
        self.page.window.min_height = 700
        self.page.window.icon = str(ASSETS_DIR / LOGO_ASSET)

    def _build_section_tabs(self) -> list[ft.Control]:
        sections = [
            ("text", "Text Studio", ft.Icons.TEXT_FIELDS_ROUNDED),
            ("document", "PDF / Word / TXT", ft.Icons.DESCRIPTION_ROUNDED),
        ]
        tabs: list[ft.Control] = []
        for key, title, icon in sections:
            selected = self._active_section == key
            tabs.append(
                ft.Container(
                    height=38,
                    padding=ft.Padding.symmetric(horizontal=16),
                    border_radius=ft.BorderRadius.all(AppRadius.MD),
                    bgcolor=(
                        AppColors.PURPLE_SOFT if selected else AppColors.CARD
                    ),
                    border=ft.Border.all(
                        1,
                        AppColors.PRIMARY_PURPLE if selected else AppColors.BORDER,
                    ),
                    shadow=AppShadows.purple_glow(0.18, 12) if selected else None,
                    ink=True,
                    on_click=lambda _, s=key: self._on_switch_section(s),
                    content=ft.Row(
                        spacing=8,
                        tight=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(
                                icon,
                                size=16,
                                color=(
                                    AppColors.SECONDARY_PURPLE
                                    if selected
                                    else AppColors.TEXT_SECONDARY
                                ),
                            ),
                            ft.Text(
                                title,
                                size=AppTypography.CAPTION,
                                weight=(
                                    ft.FontWeight.W_600
                                    if selected
                                    else ft.FontWeight.W_500
                                ),
                                color=(
                                    AppColors.TEXT_PRIMARY
                                    if selected
                                    else AppColors.TEXT_SECONDARY
                                ),
                            ),
                        ],
                    ),
                )
            )
        return tabs

    def _build_tone_chips(self) -> list[ft.Control]:
        chips: list[ft.Control] = []
        for tone, _ in TONES:
            selected = tone == self._selected_tone
            chips.append(
                ft.Container(
                    col={"xs": 6},
                    height=36,
                    alignment=ft.Alignment.CENTER,
                    border_radius=ft.BorderRadius.all(AppRadius.MD),
                    bgcolor=(
                        ft.Colors.with_opacity(0.18, AppColors.PRIMARY_PURPLE)
                        if selected
                        else AppColors.INPUT_BG
                    ),
                    border=ft.Border.all(
                        1,
                        AppColors.PRIMARY_PURPLE if selected else AppColors.BORDER,
                    ),
                    ink=True,
                    on_click=lambda _, t=tone: self._on_tone_select(t),
                    content=ft.Text(
                        tone,
                        size=AppTypography.CAPTION,
                        weight=ft.FontWeight.W_600 if selected else ft.FontWeight.W_500,
                        color=(
                            AppColors.TEXT_PRIMARY
                            if selected
                            else AppColors.TEXT_SECONDARY
                        ),
                    ),
                )
            )
        return chips

    def _build_header(self) -> ft.Control:
        logo = ft.Container(
            width=44,
            height=44,
            border_radius=ft.BorderRadius.all(AppRadius.MD),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            border=ft.Border.all(
                1, ft.Colors.with_opacity(0.45, AppColors.SECONDARY_PURPLE)
            ),
            shadow=AppShadows.purple_glow(0.35, 16),
            content=ft.Image(
                src=LOGO_ASSET,
                width=44,
                height=44,
                fit=ft.BoxFit.COVER,
                scale=1.22,
                error_content=ft.Icon(
                    ft.Icons.GRAPHIC_EQ,
                    color=AppColors.TEXT_PRIMARY,
                    size=22,
                ),
            ),
        )

        status_badge = ft.Container(
            padding=ft.Padding.symmetric(horizontal=12, vertical=6),
            bgcolor=AppColors.ELEVATED,
            border_radius=ft.BorderRadius.all(AppRadius.PILL),
            border=ft.Border.all(1, AppColors.BORDER),
            content=ft.Row(
                spacing=8,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[self._status_dot, self._status_label],
            ),
        )

        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=AppSpacing.MD, vertical=10),
            border_radius=ft.BorderRadius.all(AppRadius.LG),
            border=ft.Border.all(
                1, ft.Colors.with_opacity(0.25, AppColors.PRIMARY_PURPLE)
            ),
            gradient=ft.LinearGradient(
                begin=ft.Alignment.TOP_LEFT,
                end=ft.Alignment.BOTTOM_RIGHT,
                colors=[
                    ft.Colors.with_opacity(0.20, AppColors.PRIMARY_PURPLE),
                    AppColors.CARD,
                ],
            ),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
                controls=[
                    ft.Row(
                        spacing=12,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            logo,
                            ft.Column(
                                spacing=1,
                                controls=[
                                    ft.Row(
                                        spacing=8,
                                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                        controls=[
                                            ft.Text(
                                                APP_NAME,
                                                size=20,
                                                weight=ft.FontWeight.W_700,
                                                color=AppColors.TEXT_PRIMARY,
                                            ),
                                            ft.Container(
                                                padding=ft.Padding.symmetric(
                                                    horizontal=8, vertical=2
                                                ),
                                                bgcolor=AppColors.PURPLE_SOFT,
                                                border_radius=ft.BorderRadius.all(
                                                    AppRadius.PILL
                                                ),
                                                content=ft.Text(
                                                    APP_VERSION,
                                                    size=10,
                                                    weight=ft.FontWeight.W_600,
                                                    color=AppColors.SECONDARY_PURPLE,
                                                ),
                                            ),
                                        ],
                                    ),
                                    ft.Text(
                                        "Turn your words and documents into natural-sounding speech.",
                                        size=AppTypography.MICRO,
                                        color=AppColors.TEXT_SECONDARY,
                                    ),
                                ],
                            ),
                        ],
                    ),
                    status_badge,
                ],
            ),
        )

    def _build_editor_card(self) -> ft.Control:
        clear_btn = ft.Container(
            height=32,
            padding=ft.Padding.symmetric(horizontal=12),
            border_radius=ft.BorderRadius.all(AppRadius.SM),
            bgcolor=AppColors.ELEVATED,
            border=ft.Border.all(1, AppColors.BORDER),
            ink=True,
            on_click=self._on_clear_click,
            content=ft.Row(
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.DELETE_OUTLINE_ROUNDED,
                        size=15,
                        color=AppColors.TEXT_SECONDARY,
                    ),
                    ft.Text(
                        "Clear",
                        size=AppTypography.CAPTION,
                        weight=ft.FontWeight.W_500,
                        color=AppColors.TEXT_SECONDARY,
                    ),
                ],
            ),
        )

        header = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Row(
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        icon_badge(ft.Icons.TEXT_FIELDS_ROUNDED, size=32, icon_size=16),
                        ft.Column(
                            spacing=1,
                            controls=[
                                ft.Text(
                                    "Your Text",
                                    size=AppTypography.CARD_TITLE,
                                    weight=ft.FontWeight.W_600,
                                    color=AppColors.TEXT_PRIMARY,
                                ),
                                ft.Text(
                                    "Supports Persian, English, and multilingual scripts",
                                    size=AppTypography.MICRO,
                                    color=AppColors.TEXT_SECONDARY,
                                ),
                            ],
                        ),
                    ],
                ),
                clear_btn,
            ],
        )

        adapt_row = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Row(
                    spacing=8,
                    tight=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        self._adapt_switch,
                        ft.Text(
                            "Smart AI Adapt (rewrite/translate to selected language & tone)",
                            size=AppTypography.CAPTION,
                            color=AppColors.TEXT_SECONDARY,
                        ),
                    ],
                ),
                self._char_counter,
            ],
        )

        return surface_card(
            expand=7,
            padding=AppSpacing.MD,
            content=ft.Column(
                expand=True,
                spacing=10,
                controls=[
                    header,
                    self._text_field,
                    adapt_row,
                    ft.Divider(height=1, color=AppColors.BORDER_SUBTLE),
                    ft.Row(controls=[self._generate_button]),
                ],
            ),
        )

    def _build_controls_card(self) -> ft.Control:
        header = ft.Row(
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                icon_badge(ft.Icons.TUNE_ROUNDED, size=32, icon_size=16),
                ft.Column(
                    spacing=1,
                    controls=[
                        ft.Text(
                            "Language & Tone",
                            size=AppTypography.CARD_TITLE,
                            weight=ft.FontWeight.W_600,
                            color=AppColors.TEXT_PRIMARY,
                        ),
                        ft.Text(
                            "Choose spoken language, vocal tone, and AI voice",
                            size=AppTypography.MICRO,
                            color=AppColors.TEXT_SECONDARY,
                        ),
                    ],
                ),
            ],
        )

        return surface_card(
            expand=5,
            padding=AppSpacing.MD,
            content=ft.Column(
                expand=True,
                spacing=12,
                controls=[
                    header,
                    ft.Divider(height=1, color=AppColors.BORDER_SUBTLE),
                    ft.Column(
                        spacing=5,
                        controls=[
                            ft.Text(
                                "Language",
                                size=AppTypography.CAPTION,
                                weight=ft.FontWeight.W_500,
                                color=AppColors.TEXT_SECONDARY,
                            ),
                            ft.Row(controls=[self._language_dropdown]),
                        ],
                    ),
                    ft.Column(
                        spacing=6,
                        controls=[
                            ft.Text(
                                "Tone / Style",
                                size=AppTypography.CAPTION,
                                weight=ft.FontWeight.W_500,
                                color=AppColors.TEXT_SECONDARY,
                            ),
                            self._tone_grid,
                            self._tone_hint,
                        ],
                    ),
                    ft.Divider(height=1, color=AppColors.BORDER_SUBTLE),
                    ft.Column(
                        spacing=5,
                        controls=[
                            ft.Text(
                                "Voice",
                                size=AppTypography.CAPTION,
                                weight=ft.FontWeight.W_500,
                                color=AppColors.TEXT_SECONDARY,
                            ),
                            ft.Row(controls=[self._voice_dropdown]),
                        ],
                    ),
                ],
            ),
        )

    def _build_text_studio_view(self) -> ft.Control:
        return ft.Row(
            expand=True,
            spacing=AppSpacing.MD,
            vertical_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                self._build_editor_card(),
                self._build_controls_card(),
            ],
        )

    def _build_document_studio_view(self) -> ft.Control:
        header = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
            controls=[
                ft.Row(
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        icon_badge(ft.Icons.DESCRIPTION_ROUNDED, size=32, icon_size=16),
                        ft.Column(
                            spacing=1,
                            controls=[
                                ft.Text(
                                    "Document to Voice (PDF · Word · TXT)",
                                    size=AppTypography.CARD_TITLE,
                                    weight=ft.FontWeight.W_600,
                                    color=AppColors.TEXT_PRIMARY,
                                ),
                                ft.Text(
                                    "Select file & confirm → Review extracted text & AI voice/tone → Confirm & save MP3",
                                    size=AppTypography.MICRO,
                                    color=AppColors.TEXT_SECONDARY,
                                ),
                            ],
                        ),
                    ],
                ),
                self._doc_pick_button,
            ],
        )

        extracted_header = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(
                    "Extracted Document Text",
                    size=AppTypography.CAPTION,
                    weight=ft.FontWeight.W_600,
                    color=AppColors.TEXT_SECONDARY,
                ),
                self._doc_stats_label,
            ],
        )

        return surface_card(
            expand=True,
            padding=AppSpacing.MD,
            content=ft.Column(
                expand=True,
                spacing=10,
                controls=[
                    header,
                    self._doc_confirm_box,
                    extracted_header,
                    self._doc_extracted_field,
                    self._doc_profile_panel,
                ],
            ),
        )

    def _build_page_content(self) -> ft.Control:
        return ft.Column(
            expand=True,
            spacing=10,
            controls=[
                self._build_header(),
                self._section_tabs_row,
                ft.Container(
                    expand=True,
                    content=ft.Column(
                        expand=True,
                        spacing=0,
                        controls=[
                            self._text_studio_view,
                            self._document_studio_view,
                        ],
                    ),
                ),
                self._player_bar,
            ],
        )

    def _on_switch_section(self, section: str) -> None:
        if self._is_generating or section == self._active_section:
            return
        self._active_section = section
        self._text_studio_view.visible = section == "text"
        self._document_studio_view.visible = section == "document"
        self._section_tabs_row.controls = self._build_section_tabs()
        self.page.update()

    def _on_text_change(self, e: ft.ControlEvent) -> None:
        text = e.control.value or ""
        self._char_counter.value = f"{len(text):,} / {MAX_CHARACTERS:,} characters"
        self._char_counter.update()

    def _on_clear_click(self, _: ft.ControlEvent) -> None:
        self._text_field.value = ""
        self._char_counter.value = f"0 / {MAX_CHARACTERS:,} characters"
        self._text_field.update()
        self._char_counter.update()

    def _on_adapt_toggle(self, e: ft.ControlEvent) -> None:
        self._adapt_text = bool(e.control.value)

    def _on_language_change(self, e: ft.ControlEvent) -> None:
        if e.control.value:
            self._selected_language = e.control.value

    def _on_voice_change(self, e: ft.ControlEvent) -> None:
        if e.control.value:
            self._selected_voice = e.control.value

    def _on_tone_select(self, tone: str) -> None:
        self._selected_tone = tone
        self._tone_grid.controls = self._build_tone_chips()
        self._tone_hint.value = dict(TONES)[tone]
        self._tone_grid.update()
        self._tone_hint.update()

    def _set_busy_state(
        self,
        busy: bool,
        status_text: str | None = None,
        text_btn_label: str | None = None,
        doc_extract_busy: bool = False,
        doc_generate_busy: bool = False,
    ) -> None:
        self._is_generating = busy
        self._status_label.value = (
            status_text or ("Working..." if busy else "AI Agent Ready")
        )
        self._status_dot.bgcolor = (
            AppColors.SECONDARY_PURPLE if busy else AppColors.SUCCESS
        )

        self._generate_icon.visible = not (busy and self._active_section == "text")
        self._generate_spinner.visible = busy and self._active_section == "text"
        self._generate_text.value = text_btn_label or (
            "Generating Audio..."
            if (busy and self._active_section == "text")
            else "Generate Audio"
        )
        self._generate_button.opacity = 0.75 if busy else 1.0

        self._doc_pick_button.opacity = 0.6 if busy else 1.0
        self._doc_extract_icon.visible = not doc_extract_busy
        self._doc_extract_spinner.visible = doc_extract_busy
        self._doc_extract_btn_text.value = (
            "Extracting & Analyzing..." if doc_extract_busy else "Confirm & Extract Text"
        )
        if busy:
            self._doc_extract_confirm_btn.opacity = 0.65
        else:
            self._doc_extract_confirm_btn.opacity = (
                1.0 if self._pending_doc_path is not None else 0.4
            )

        self._doc_generate_icon.visible = not doc_generate_busy
        self._doc_generate_spinner.visible = doc_generate_busy
        self._doc_generate_btn_text.value = (
            "Synthesizing & Saving..." if doc_generate_busy else "Confirm & Generate Voice"
        )
        if busy:
            self._doc_generate_confirm_btn.opacity = 0.65
        else:
            self._doc_generate_confirm_btn.opacity = (
                1.0 if self._doc_profile is not None else 0.4
            )
        self.page.update()

    @staticmethod
    def _format_file_size(num_bytes: int) -> str:
        if num_bytes < 1024:
            return f"{num_bytes} B"
        if num_bytes < 1024 * 1024:
            return f"{num_bytes / 1024:.1f} KB"
        return f"{num_bytes / (1024 * 1024):.1f} MB"

    async def _on_pick_document_click(self, _: ft.ControlEvent) -> None:
        if self._is_generating:
            return

        files = await self._file_picker.pick_files(
            dialog_title="Select PDF, Word, or TXT Document",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=list(SUPPORTED_DOCUMENT_EXTENSIONS),
            allow_multiple=False,
        )
        if not files or not files[0].path:
            return

        path = Path(files[0].path)
        self._pending_doc_path = path
        self._extracted_doc = None
        self._doc_profile = None

        ext_label = path.suffix.lstrip(".").upper() or "FILE"
        size_label = self._format_file_size(path.stat().st_size if path.exists() else 0)
        self._doc_selected_filename.value = path.name
        self._doc_selected_filename.color = AppColors.TEXT_PRIMARY
        self._doc_selected_meta.value = (
            f"{ext_label} · {size_label} — Click 'Confirm & Extract Text' to continue"
        )
        self._doc_selected_meta.color = AppColors.SECONDARY_PURPLE
        self._doc_confirm_box.border = ft.Border.all(
            1, ft.Colors.with_opacity(0.45, AppColors.PRIMARY_PURPLE)
        )
        self._doc_extract_confirm_btn.opacity = 1.0
        self._doc_reset_btn.visible = True

        self._doc_extracted_field.value = ""
        self._doc_stats_label.value = "Awaiting confirmation to extract text"
        self._reset_profile_panel()
        self.page.update()

    def _reset_profile_panel(self) -> None:
        for ctrl in (self._doc_lang_value, self._doc_tone_value, self._doc_voice_value):
            ctrl.value = "—"
            ctrl.color = AppColors.TEXT_MUTED
        self._doc_reason_text.value = (
            "AI will automatically choose language, tone, and voice after text extraction."
        )
        self._doc_reason_text.color = AppColors.TEXT_MUTED
        self._doc_profile_panel.border = ft.Border.all(1, AppColors.BORDER)
        self._doc_generate_confirm_btn.opacity = 0.4

    def _on_reset_document_click(self, _: ft.ControlEvent) -> None:
        if self._is_generating:
            return
        self._pending_doc_path = None
        self._extracted_doc = None
        self._doc_profile = None

        self._doc_selected_filename.value = "No file selected yet"
        self._doc_selected_filename.color = AppColors.TEXT_SECONDARY
        self._doc_selected_meta.value = "Choose a .pdf, .docx, .doc, or .txt file to begin"
        self._doc_selected_meta.color = AppColors.TEXT_MUTED
        self._doc_confirm_box.border = ft.Border.all(1, AppColors.BORDER)
        self._doc_extract_confirm_btn.opacity = 0.4
        self._doc_reset_btn.visible = False

        self._doc_extracted_field.value = ""
        self._doc_stats_label.value = "Awaiting document extraction"
        self._reset_profile_panel()
        self.page.update()

    async def _on_confirm_extract_click(self, _: ft.ControlEvent) -> None:
        if self._is_generating or self._pending_doc_path is None:
            if self._pending_doc_path is None:
                show_ui_notice(self.page, "Select a PDF, Word, or TXT file first.")
            return

        doc_path = self._pending_doc_path
        self._set_busy_state(
            True,
            status_text="Extracting document text...",
            doc_extract_busy=True,
        )

        try:
            extracted = await asyncio.to_thread(extract_document_text, doc_path)
            self._extracted_doc = extracted
            self._doc_extracted_field.value = extracted.text
            page_info = (
                f" · {extracted.page_count} page(s)" if extracted.page_count else ""
            )
            self._doc_stats_label.value = (
                f"{extracted.char_count:,} characters extracted{page_info}"
            )
            self._set_busy_state(
                True,
                status_text="AI selecting language, tone & voice...",
                doc_extract_busy=True,
            )

            profile = await asyncio.to_thread(
                self._tts.select_voice_profile, extracted.text
            )
            self._doc_profile = profile

            voice_labels = dict(VOICES)
            tone_descriptions = dict(TONES)
            self._doc_lang_value.value = profile.language
            self._doc_lang_value.color = AppColors.TEXT_PRIMARY
            self._doc_tone_value.value = profile.tone
            self._doc_tone_value.color = AppColors.TEXT_PRIMARY
            self._doc_voice_value.value = voice_labels.get(
                profile.voice, profile.voice.capitalize()
            )
            self._doc_voice_value.color = AppColors.TEXT_PRIMARY

            tone_desc = tone_descriptions.get(profile.tone, "")
            reason_parts = [p for p in (tone_desc, profile.reason) if p]
            self._doc_reason_text.value = " — ".join(reason_parts)
            self._doc_reason_text.color = AppColors.SECONDARY_PURPLE
            self._doc_profile_panel.border = ft.Border.all(
                1, ft.Colors.with_opacity(0.5, AppColors.PRIMARY_PURPLE)
            )
            self._doc_generate_confirm_btn.opacity = 1.0

            show_ui_notice(
                self.page,
                "Text extracted and AI profile selected. Click 'Confirm & Generate Voice' to start.",
            )
        except Exception as exc:
            show_ui_notice(self.page, f"Extraction failed: {exc}")
        finally:
            self._set_busy_state(False)

    async def _on_confirm_generate_doc_click(self, _: ft.ControlEvent) -> None:
        if self._is_generating:
            return
        if self._extracted_doc is None or self._doc_profile is None:
            show_ui_notice(
                self.page, "Select a file and click 'Confirm & Extract Text' first."
            )
            return

        self._player.stop()
        self._set_busy_state(
            True,
            status_text="Synthesizing full document...",
            doc_generate_busy=True,
        )

        try:
            result = await asyncio.to_thread(
                self._tts.synthesize_document_audio,
                text=self._extracted_doc.text,
                source_path=self._extracted_doc.source_path,
                profile=self._doc_profile,
                output_dir=PROJECT_ROOT,
            )
            self._current_audio_path = result.audio_path

            duration = self._player.load(result.audio_path)
            self._player_bar.set_audio_ready(
                language=result.language,
                tone=result.tone,
                voice=result.voice,
                duration=duration,
            )

            self._doc_reason_text.value = (
                f"Saved in project root: {result.audio_path.name} ({result.audio_path})"
            )
            self._doc_reason_text.color = AppColors.SUCCESS
            self._doc_profile_panel.border = ft.Border.all(
                1, ft.Colors.with_opacity(0.55, AppColors.SUCCESS)
            )
            show_ui_notice(
                self.page,
                f"Saved voice in project root: {result.audio_path.name}",
            )
        except Exception as exc:
            show_ui_notice(self.page, f"Document audio generation failed: {exc}")
        finally:
            self._set_busy_state(False)

    async def _on_generate_click(self, _: ft.ControlEvent) -> None:
        if self._is_generating:
            return

        text = (self._text_field.value or "").strip()
        if not text:
            show_ui_notice(self.page, "Please enter some text first.")
            return

        self._player.stop()
        self._set_busy_state(
            True,
            status_text="Generating...",
            text_btn_label="Generating Audio...",
        )

        try:
            result = await asyncio.to_thread(
                self._tts.synthesize_speech,
                text=text,
                language=self._selected_language,
                tone=self._selected_tone,
                voice=self._selected_voice,
                adapt_text=self._adapt_text,
            )
            self._current_audio_path = result.audio_path
            if self._adapt_text and result.spoken_text != text:
                self._text_field.value = result.spoken_text
                self._char_counter.value = (
                    f"{len(result.spoken_text):,} / {MAX_CHARACTERS:,} characters"
                )

            duration = self._player.load(result.audio_path)
            self._player_bar.set_audio_ready(
                language=result.language,
                tone=result.tone,
                voice=result.voice,
                duration=duration,
            )
            show_ui_notice(self.page, "Audio generated successfully. Ready to play or download.")
        except Exception as exc:
            show_ui_notice(self.page, f"Generation failed: {exc}")
        finally:
            self._set_busy_state(False)

    def _on_toggle_play(self) -> None:
        if self._current_audio_path is None:
            return
        try:
            if self._player.is_playing:
                self._player.pause()
                self._player_bar.update_playback(
                    is_playing=False,
                    position=self._player.position,
                    duration=self._player.duration,
                )
                self._player_bar.update()
            else:
                self._player.play()
                self._player_bar.update_playback(
                    is_playing=True,
                    position=self._player.position,
                    duration=self._player.duration,
                )
                self._player_bar.update()
                if not self._ticker_running:
                    self.page.run_task(self._playback_ticker)
        except Exception as exc:
            show_ui_notice(self.page, f"Playback error: {exc}")

    async def _playback_ticker(self) -> None:
        self._ticker_running = True
        try:
            while self._player.is_playing:
                self._player_bar.update_playback(
                    is_playing=True,
                    position=self._player.position,
                    duration=self._player.duration,
                )
                self._player_bar.update()
                await asyncio.sleep(0.2)

            self._player_bar.update_playback(
                is_playing=False,
                position=self._player.position,
                duration=self._player.duration,
            )
            self._player_bar.update()
        finally:
            self._ticker_running = False

    async def _on_download_click(self) -> None:
        if self._current_audio_path is None or not self._current_audio_path.exists():
            show_ui_notice(self.page, "Generate audio before downloading.")
            return

        default_name = self._current_audio_path.name
        if default_name.startswith("voxora_"):
            default_name = f"voxora_{self._selected_voice}_{int(time.time())}.mp3"
        audio_bytes = self._current_audio_path.read_bytes()

        try:
            chosen_path = await self._file_picker.save_file(
                dialog_title="Save Generated Audio",
                file_name=default_name,
                allowed_extensions=["mp3"],
                src_bytes=audio_bytes,
            )
            if chosen_path:
                dest = Path(chosen_path)
                if dest.suffix.lower() != ".mp3":
                    dest = dest.with_suffix(".mp3")
                shutil.copy2(self._current_audio_path, dest)
                show_ui_notice(self.page, f"Saved to {dest}")
                return
        except Exception:
            pass

        downloads_dir = Path.home() / "Downloads"
        if downloads_dir.exists():
            fallback_dest = downloads_dir / default_name
            shutil.copy2(self._current_audio_path, fallback_dest)
            show_ui_notice(self.page, f"Saved to {fallback_dest}")
        else:
            show_ui_notice(self.page, f"Audio file available at {self._current_audio_path}")

    def _on_resize(self, _: ft.ControlEvent) -> None:
        self._apply_responsive_padding(self.page.width or 1200)
        self.page.update()

    def _apply_responsive_padding(self, width: float) -> None:
        is_compact = width < 820
        self._root_container.padding = ft.Padding.symmetric(
            horizontal=AppSpacing.MD if is_compact else AppSpacing.LG,
            vertical=12 if is_compact else 14,
        )

    def _on_close(self, _: ft.ControlEvent) -> None:
        self._player.stop()


def run_app() -> None:
    """Launch the two-section Voxora Flet application."""

    def main(page: ft.Page) -> None:
        VoxoraApp(page)

    ft.run(main, assets_dir=str(ASSETS_DIR))
