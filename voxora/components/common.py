"""Reusable UI primitives and helper components for Voxora."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from voxora.theme import AppColors, AppRadius, AppShadows, AppSpacing, AppTypography


def show_ui_notice(page: ft.Page | None, message: str) -> None:
    """Display a subtle UI-only toast notification using Flet's SnackBar."""
    if page is None:
        return
    snack = ft.SnackBar(
        content=ft.Row(
            controls=[
                ft.Icon(ft.Icons.AUTO_AWESOME, color=AppColors.SECONDARY_PURPLE, size=18),
                ft.Text(
                    message,
                    color=AppColors.TEXT_PRIMARY,
                    size=AppTypography.BODY,
                    weight=ft.FontWeight.W_500,
                ),
            ],
            spacing=10,
            tight=True,
        ),
        bgcolor=AppColors.ELEVATED,
        behavior=ft.SnackBarBehavior.FLOATING,
        shape=ft.RoundedRectangleBorder(radius=AppRadius.MD),
        duration=2400,
    )
    page.show_dialog(snack)


def surface_card(
    content: ft.Control,
    padding: int | ft.Padding = AppSpacing.LG,
    bgcolor: str = AppColors.CARD,
    border_color: str = AppColors.BORDER,
    radius: int = AppRadius.LG,
    glow: bool = False,
    expand: bool | int | None = None,
    col: dict[str, int] | int | None = None,
) -> ft.Container:
    """Create a consistent rounded surface card with subtle border and optional purple glow."""
    resolved_padding = ft.Padding.all(padding) if isinstance(padding, (int, float)) else padding
    kwargs: dict[str, Any] = {
        "content": content,
        "padding": resolved_padding,
        "bgcolor": bgcolor,
        "border": ft.Border.all(1, border_color),
        "border_radius": ft.BorderRadius.all(radius),
        "shadow": AppShadows.purple_glow(0.14, 24) if glow else AppShadows.card_elevation(),
    }
    if expand is not None:
        kwargs["expand"] = expand
    if col is not None:
        kwargs["col"] = col
    return ft.Container(**kwargs)


def icon_badge(
    icon: Any,
    size: int = 40,
    icon_size: int = 20,
    bgcolor: str = AppColors.PURPLE_SOFT,
    icon_color: str = AppColors.SECONDARY_PURPLE,
    border_color: str | None = None,
) -> ft.Container:
    """Rounded square icon container with subtle purple accent."""
    return ft.Container(
        width=size,
        height=size,
        alignment=ft.Alignment.CENTER,
        bgcolor=bgcolor,
        border_radius=ft.BorderRadius.all(AppRadius.MD),
        border=ft.Border.all(
            1,
            border_color or ft.Colors.with_opacity(0.28, AppColors.PRIMARY_PURPLE),
        ),
        content=ft.Icon(icon, size=icon_size, color=icon_color),
    )


def status_pill(label: str = "AI Agent Ready") -> ft.Container:
    """Compact status badge with a live-looking indicator dot."""
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=12, vertical=7),
        bgcolor=AppColors.ELEVATED,
        border_radius=ft.BorderRadius.all(AppRadius.PILL),
        border=ft.Border.all(1, AppColors.BORDER),
        content=ft.Row(
            spacing=8,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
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
                ),
                ft.Text(
                    label,
                    size=AppTypography.CAPTION,
                    weight=ft.FontWeight.W_600,
                    color=AppColors.TEXT_PRIMARY,
                ),
            ],
        ),
    )


def section_header(
    title: str,
    subtitle: str | None = None,
    trailing: ft.Control | None = None,
) -> ft.Row:
    """Consistent section heading with optional subtitle and trailing action."""
    text_controls: list[ft.Control] = [
        ft.Text(
            title,
            size=AppTypography.SECTION_TITLE,
            weight=ft.FontWeight.W_600,
            color=AppColors.TEXT_PRIMARY,
        )
    ]
    if subtitle:
        text_controls.append(
            ft.Text(
                subtitle,
                size=AppTypography.CAPTION,
                color=AppColors.TEXT_SECONDARY,
            )
        )

    controls: list[ft.Control] = [
        ft.Column(controls=text_controls, spacing=2, expand=True),
    ]
    if trailing is not None:
        controls.append(trailing)

    return ft.Row(
        controls=controls,
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def primary_gradient_button(
    label: str,
    icon: Any = ft.Icons.AUTO_AWESOME,
    on_click: Callable[[Any], Any] | None = None,
    height: int = 48,
    expand: bool = False,
) -> ft.Container:
    """Modern purple gradient CTA button with subtle glow."""
    return ft.Container(
        height=height,
        expand=expand,
        ink=True,
        on_click=on_click,
        border_radius=ft.BorderRadius.all(AppRadius.MD),
        padding=ft.Padding.symmetric(horizontal=22, vertical=0),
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
                ft.Icon(icon, color=AppColors.TEXT_PRIMARY, size=18),
                ft.Text(
                    label,
                    color=AppColors.TEXT_PRIMARY,
                    size=AppTypography.BODY,
                    weight=ft.FontWeight.W_600,
                ),
            ],
        ),
    )


def tag_pill(
    text: str,
    bgcolor: str = AppColors.ELEVATED,
    color: str = AppColors.TEXT_SECONDARY,
    border_color: str = AppColors.BORDER,
) -> ft.Container:
    """Small metadata pill used across cards and voice tags."""
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=9, vertical=4),
        bgcolor=bgcolor,
        border_radius=ft.BorderRadius.all(AppRadius.PILL),
        border=ft.Border.all(1, border_color),
        content=ft.Text(
            text,
            size=AppTypography.MICRO,
            weight=ft.FontWeight.W_500,
            color=color,
        ),
    )
