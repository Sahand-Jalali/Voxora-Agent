"""Audio player bar component for Voxora single-page TTS studio."""

from __future__ import annotations

from typing import Callable

import flet as ft

from voxora.services import format_duration
from voxora.theme import AppColors, AppRadius, AppShadows, AppSpacing, AppTypography


class PlayerBar(ft.Container):
    """Inline audio player with play/pause, progress bar, duration, and download."""

    def __init__(
        self,
        on_toggle_play: Callable[[], None],
        on_download: Callable[[], None],
    ) -> None:
        self._on_toggle_play = on_toggle_play
        self._on_download = on_download
        self._has_audio = False

        self._play_icon = ft.Icon(
            ft.Icons.PLAY_ARROW_ROUNDED,
            color=AppColors.TEXT_MUTED,
            size=22,
        )
        self._play_button = ft.Container(
            width=46,
            height=46,
            border_radius=ft.BorderRadius.all(AppRadius.PILL),
            alignment=ft.Alignment.CENTER,
            bgcolor=AppColors.CARD,
            border=ft.Border.all(1, AppColors.BORDER),
            tooltip="Play / Pause audio",
            on_click=lambda _: self._on_toggle_play() if self._has_audio else None,
            content=self._play_icon,
        )

        self._title_text = ft.Text(
            "No audio generated yet",
            size=AppTypography.CAPTION,
            weight=ft.FontWeight.W_600,
            color=AppColors.TEXT_SECONDARY,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self._meta_text = ft.Text(
            "Select language & tone, then click Generate Audio",
            size=AppTypography.MICRO,
            color=AppColors.TEXT_MUTED,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self._time_text = ft.Text(
            "00:00 / 00:00",
            size=AppTypography.CAPTION,
            weight=ft.FontWeight.W_500,
            color=AppColors.TEXT_MUTED,
        )
        self._progress_bar = ft.ProgressBar(
            value=0.0,
            bar_height=6,
            color=AppColors.PRIMARY_PURPLE,
            bgcolor=AppColors.BORDER,
            border_radius=ft.BorderRadius.all(AppRadius.PILL),
        )

        self._download_icon = ft.Icon(
            ft.Icons.DOWNLOAD_ROUNDED,
            size=17,
            color=AppColors.TEXT_MUTED,
        )
        self._download_label = ft.Text(
            "Download",
            size=AppTypography.CAPTION,
            weight=ft.FontWeight.W_600,
            color=AppColors.TEXT_MUTED,
        )
        self._download_button = ft.Container(
            height=40,
            padding=ft.Padding.symmetric(horizontal=14),
            border_radius=ft.BorderRadius.all(AppRadius.MD),
            bgcolor=AppColors.CARD,
            border=ft.Border.all(1, AppColors.BORDER),
            tooltip="Download MP3",
            on_click=lambda _: self._on_download() if self._has_audio else None,
            content=ft.Row(
                spacing=7,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[self._download_icon, self._download_label],
            ),
        )

        super().__init__(
            padding=ft.Padding.all(AppSpacing.MD),
            bgcolor=AppColors.ELEVATED,
            border_radius=ft.BorderRadius.all(AppRadius.MD),
            border=ft.Border.all(1, AppColors.BORDER),
            content=ft.Row(
                spacing=14,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    self._play_button,
                    ft.Column(
                        spacing=5,
                        expand=True,
                        controls=[
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Column(
                                        spacing=1,
                                        expand=True,
                                        controls=[self._title_text, self._meta_text],
                                    ),
                                    self._time_text,
                                ],
                            ),
                            self._progress_bar,
                        ],
                    ),
                    self._download_button,
                ],
            ),
        )

    def set_audio_ready(self, language: str, tone: str, voice: str, duration: float) -> None:
        """Enable player controls for a newly generated audio file."""
        self._has_audio = True
        self._play_button.gradient = ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=[AppColors.PRIMARY_PURPLE, AppColors.PRIMARY_PURPLE_DARK],
        )
        self._play_button.border = ft.Border.all(
            1, ft.Colors.with_opacity(0.5, AppColors.SECONDARY_PURPLE)
        )
        self._play_button.shadow = AppShadows.purple_glow(0.32, 16)
        self._play_button.ink = True
        self._play_icon.color = AppColors.TEXT_PRIMARY

        self._download_button.ink = True
        self._download_button.border = ft.Border.all(
            1, ft.Colors.with_opacity(0.45, AppColors.PRIMARY_PURPLE)
        )
        self._download_icon.color = AppColors.SECONDARY_PURPLE
        self._download_label.color = AppColors.TEXT_PRIMARY

        self._title_text.value = "Generated Speech Ready"
        self._title_text.color = AppColors.TEXT_PRIMARY
        self._meta_text.value = f"{language} · {tone} · {voice.capitalize()}"
        self._meta_text.color = AppColors.SECONDARY_PURPLE
        self.update_playback(is_playing=False, position=0.0, duration=duration)

    def update_playback(self, is_playing: bool, position: float, duration: float) -> None:
        """Update play/pause icon, progress bar, and MM:SS counter."""
        if not self._has_audio:
            return
        self._play_icon.name = (
            ft.Icons.PAUSE_ROUNDED if is_playing else ft.Icons.PLAY_ARROW_ROUNDED
        )
        self._title_text.value = (
            "Playing audio..." if is_playing else "Generated Speech Ready"
        )
        self._progress_bar.value = (
            min(1.0, max(0.0, position / duration)) if duration > 0 else 0.0
        )
        self._time_text.value = f"{format_duration(position)} / {format_duration(duration)}"
        self._time_text.color = AppColors.TEXT_SECONDARY
