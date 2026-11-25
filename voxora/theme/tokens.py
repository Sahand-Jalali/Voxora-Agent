"""Design tokens, colors, typography, and theme configuration for Voxora."""

from __future__ import annotations

import flet as ft


class AppColors:
    """Core Purple & Black color palette for Voxora."""

    BACKGROUND = "#09090F"
    SIDEBAR = "#0D0D16"
    CARD = "#141420"
    ELEVATED = "#1B1B2A"
    INPUT_BG = "#0F0F18"

    PRIMARY_PURPLE = "#8B5CF6"
    PRIMARY_PURPLE_DARK = "#6D28D9"
    SECONDARY_PURPLE = "#A78BFA"
    PURPLE_SOFT = "#221B3A"

    TEXT_PRIMARY = "#F8FAFC"
    TEXT_SECONDARY = "#9494A8"
    TEXT_MUTED = "#64647A"

    BORDER = "#252536"
    BORDER_SUBTLE = "#1D1D2B"
    BORDER_FOCUS = "#8B5CF6"

    SUCCESS = "#10B981"
    SUCCESS_SOFT = "#0F2922"


class AppRadius:
    """Consistent corner radius scale."""

    SM = 8
    MD = 12
    LG = 16
    XL = 20
    PILL = 999


class AppSpacing:
    """Consistent spacing scale."""

    XS = 6
    SM = 12
    MD = 16
    LG = 24
    XL = 32


class AppTypography:
    """Consistent font sizes and text styles."""

    PAGE_TITLE = 26
    SECTION_TITLE = 18
    CARD_TITLE = 15
    BODY = 14
    CAPTION = 12
    MICRO = 11


class AppShadows:
    """Subtle glow and elevation shadows."""

    @staticmethod
    def purple_glow(opacity: float = 0.28, blur: int = 22) -> list[ft.BoxShadow]:
        return [
            ft.BoxShadow(
                spread_radius=0,
                blur_radius=blur,
                color=ft.Colors.with_opacity(opacity, AppColors.PRIMARY_PURPLE),
                offset=ft.Offset(0, 6),
            )
        ]

    @staticmethod
    def card_elevation() -> list[ft.BoxShadow]:
        return [
            ft.BoxShadow(
                spread_radius=0,
                blur_radius=18,
                color=ft.Colors.with_opacity(0.28, "#000000"),
                offset=ft.Offset(0, 8),
            )
        ]


def input_border_style(radius: int = AppRadius.MD) -> dict[ft.ControlState, ft.InputBorder]:
    """Return consistent default and focused outline borders for form controls."""
    return {
        ft.ControlState.DEFAULT: ft.OutlineInputBorder(
            border_radius=ft.BorderRadius.all(radius),
            side=ft.BorderSide(1, AppColors.BORDER),
        ),
        ft.ControlState.HOVERED: ft.OutlineInputBorder(
            border_radius=ft.BorderRadius.all(radius),
            side=ft.BorderSide(1, AppColors.SECONDARY_PURPLE),
        ),
        ft.ControlState.FOCUSED: ft.OutlineInputBorder(
            border_radius=ft.BorderRadius.all(radius),
            side=ft.BorderSide(1.5, AppColors.PRIMARY_PURPLE),
        ),
    }


def build_app_theme() -> ft.Theme:
    """Build the dark Material 3 theme tailored to Voxora's Purple & Black palette."""
    return ft.Theme(
        color_scheme_seed=AppColors.PRIMARY_PURPLE,
        use_material3=True,
        scaffold_bgcolor=AppColors.BACKGROUND,
        divider_color=AppColors.BORDER,
        color_scheme=ft.ColorScheme(
            primary=AppColors.PRIMARY_PURPLE,
            on_primary=AppColors.TEXT_PRIMARY,
            secondary=AppColors.SECONDARY_PURPLE,
            surface=AppColors.CARD,
            on_surface=AppColors.TEXT_PRIMARY,
            outline=AppColors.BORDER,
        ),
    )
