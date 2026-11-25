"""Single-page Voxora AI Voice Studio application."""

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
from voxora.config import APP_NAME, APP_SUBTITLE, APP_VERSION, LANGUAGES, TONES, VOICES
from voxora.services import LocalAudioPlayer, TtsService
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
    """Single-page desktop TTS studio powered by GapGPT OpenAI-compatible API."""

    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self._tts = TtsService()
        self._player = LocalAudioPlayer()

        self._selected_language = LANGUAGES[0][1]
        self._selected_tone = TONES[0][0]
        self._selected_voice = VOICES[0][0]
        self._adapt_text = False
        self._is_generating = False
        self._current_audio_path: Path | None = None
        self._ticker_running = False

        self._configure_page()

        self._file_picker = ft.FilePicker()
        self.page.services.append(self._file_picker)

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

        self._char_counter = ft.Text(
            f"0 / {MAX_CHARACTERS:,} characters",
            size=AppTypography.CAPTION,
            color=AppColors.TEXT_SECONDARY,
        )

        self._text_field = ft.TextField(
            multiline=True,
            min_lines=8,
            max_lines=12,
            hint_text="Enter or paste your text here...",
            hint_style=ft.TextStyle(color=AppColors.TEXT_MUTED, size=AppTypography.BODY),
            text_style=ft.TextStyle(
                color=AppColors.TEXT_PRIMARY,
                size=AppTypography.BODY,
                height=1.6,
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
            content_padding=ft.Padding.symmetric(horizontal=14, vertical=12),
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
            content_padding=ft.Padding.symmetric(horizontal=14, vertical=12),
            leading_icon=ft.Icons.RECORD_VOICE_OVER_ROUNDED,
            on_select=self._on_voice_change,
        )

        self._tone_hint = ft.Text(
            dict(TONES)[self._selected_tone],
            size=AppTypography.MICRO,
            color=AppColors.TEXT_SECONDARY,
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
        self._generate_button = ft.Container(
            height=50,
            expand=True,
            ink=True,
            on_click=self._on_generate_click,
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
                controls=[
                    self._generate_icon,
                    self._generate_spinner,
                    self._generate_text,
                ],
            ),
        )

        self._player_bar = PlayerBar(
            on_toggle_play=self._on_toggle_play,
            on_download=self._on_download_click,
        )

        self._root_container = ft.Container(
            expand=True,
            bgcolor=AppColors.BACKGROUND,
            padding=ft.Padding.symmetric(horizontal=AppSpacing.LG, vertical=AppSpacing.LG),
            alignment=ft.Alignment.TOP_CENTER,
            content=ft.Container(
                width=1160,
                content=self._build_page_content(),
            ),
        )

        self.page.on_resize = self._on_resize
        self.page.on_close = self._on_close
        self.page.add(self._root_container)
        self._apply_responsive_padding(self.page.width or 1200)

    def _configure_page(self) -> None:
        self.page.title = f"{APP_NAME} – {APP_SUBTITLE}"
        self.page.bgcolor = AppColors.BACKGROUND
        self.page.padding = 0
        self.page.spacing = 0
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.theme = build_app_theme()
        self.page.dark_theme = build_app_theme()
        self.page.window.width = 1180
        self.page.window.height = 780
        self.page.window.min_width = 500
        self.page.window.min_height = 600
        self.page.window.icon = str(ASSETS_DIR / LOGO_ASSET)

    def _build_tone_chips(self) -> list[ft.Control]:
        chips: list[ft.Control] = []
        for tone, _ in TONES:
            selected = tone == self._selected_tone
            chips.append(
                ft.Container(
                    col={"xs": 6},
                    height=38,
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
            width=50,
            height=50,
            border_radius=ft.BorderRadius.all(AppRadius.MD + 2),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            border=ft.Border.all(
                1, ft.Colors.with_opacity(0.45, AppColors.SECONDARY_PURPLE)
            ),
            shadow=AppShadows.purple_glow(0.35, 18),
            content=ft.Image(
                src=LOGO_ASSET,
                width=50,
                height=50,
                fit=ft.BoxFit.COVER,
                scale=1.22,
                error_content=ft.Icon(
                    ft.Icons.GRAPHIC_EQ,
                    color=AppColors.TEXT_PRIMARY,
                    size=24,
                ),
            ),
        )

        status_badge = ft.Container(
            padding=ft.Padding.symmetric(horizontal=12, vertical=7),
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
            padding=ft.Padding.symmetric(horizontal=AppSpacing.LG, vertical=AppSpacing.MD),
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
                wrap=True,
                spacing=12,
                controls=[
                    ft.Row(
                        spacing=14,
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
                                                size=22,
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
                                        "Turn your words into natural-sounding speech.",
                                        size=AppTypography.CAPTION,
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
            height=34,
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
                        icon_badge(ft.Icons.TEXT_FIELDS_ROUNDED, size=34, icon_size=17),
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
            wrap=True,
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
            col={"xs": 12, "lg": 7},
            padding=AppSpacing.LG,
            content=ft.Column(
                spacing=AppSpacing.MD,
                controls=[
                    header,
                    self._text_field,
                    adapt_row,
                    ft.Divider(height=1, color=AppColors.BORDER_SUBTLE),
                    ft.Row(controls=[self._generate_button]),
                    self._player_bar,
                ],
            ),
        )

    def _build_controls_card(self) -> ft.Control:
        header = ft.Row(
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                icon_badge(ft.Icons.TUNE_ROUNDED, size=34, icon_size=17),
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
            col={"xs": 12, "lg": 5},
            padding=AppSpacing.LG,
            content=ft.Column(
                spacing=AppSpacing.MD,
                controls=[
                    header,
                    ft.Divider(height=1, color=AppColors.BORDER_SUBTLE),
                    ft.Column(
                        spacing=6,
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
                        spacing=8,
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
                        spacing=6,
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

    def _build_page_content(self) -> ft.Control:
        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            spacing=AppSpacing.LG,
            controls=[
                self._build_header(),
                ft.ResponsiveRow(
                    spacing=AppSpacing.MD,
                    run_spacing=AppSpacing.MD,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        self._build_editor_card(),
                        self._build_controls_card(),
                    ],
                ),
            ],
        )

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

    def _set_generating(self, generating: bool) -> None:
        self._is_generating = generating
        self._generate_icon.visible = not generating
        self._generate_spinner.visible = generating
        self._generate_text.value = "Generating Audio..." if generating else "Generate Audio"
        self._generate_button.opacity = 0.85 if generating else 1.0
        self._status_label.value = "Generating..." if generating else "AI Agent Ready"
        self._status_dot.bgcolor = (
            AppColors.SECONDARY_PURPLE if generating else AppColors.SUCCESS
        )
        self.page.update()

    async def _on_generate_click(self, _: ft.ControlEvent) -> None:
        if self._is_generating:
            return

        text = (self._text_field.value or "").strip()
        if not text:
            show_ui_notice(self.page, "Please enter some text first.")
            return

        self._player.stop()
        self._set_generating(True)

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
            self._set_generating(False)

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

        # Fallback if dialog was cancelled or unavailable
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
        is_compact = width < 760
        self._root_container.padding = ft.Padding.symmetric(
            horizontal=AppSpacing.MD if is_compact else AppSpacing.LG + 4,
            vertical=AppSpacing.MD if is_compact else AppSpacing.LG,
        )

    def _on_close(self, _: ft.ControlEvent) -> None:
        self._player.stop()


def run_app() -> None:
    """Launch the single-page Voxora Flet application."""

    def main(page: ft.Page) -> None:
        VoxoraApp(page)

    ft.run(main, assets_dir=str(ASSETS_DIR))
