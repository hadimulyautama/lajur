"""Validated native company profile writes with revision CAS and private logos."""

from __future__ import annotations

import hashlib
import io
import json
import re
import warnings
from dataclasses import asdict, dataclass
from typing import Any

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from lajur.security import AccessDenied

from .company_profile_models import CompanyLogo, CompanyProfile, CompanyProfileVersion
from .models import AuditEvent, Company, Membership

MAX_LOGO_BYTES = 1024 * 1024


@dataclass(frozen=True)
class ProfileData:
    name: str
    email: str
    phone: str
    billing_address: str
    shipping_address: str
    country: str
    tax_number: str


@dataclass(frozen=True)
class LogoData:
    content: bytes
    content_type: str
    width: int
    height: int

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.content).hexdigest()


def authorize_profile(user, company_id, write: bool = False):
    member = (
        Membership.objects.select_related("company", "role")
        .filter(
            user=user,
            user__is_active=True,
            company_id=company_id,
            active=True,
            company__active=True,
            role__company_id=F("company_id"),
        )
        .first()
    )
    allowed = member.role.permissions.get("write" if write else "read", []) if member else []
    if (
        not member
        or ("configuration" not in allowed and "*" not in allowed)
        or (write and member.role.base_role != "owner")
    ):
        raise AccessDenied(
            "Profil perusahaan memerlukan izin konfigurasi; perubahan hanya oleh pemilik aktif."
        )
    return member


def _text(value: Any, label: str, maximum: int, required: bool = False, multiline: bool = False) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{label} harus berupa teks.")
    value = value.replace("\r\n", "\n").strip()
    if (
        len(value) > maximum
        or (required and not value)
        or any((ord(ch) < 32 and not (multiline and ch in "\n\t")) or ord(ch) == 127 for ch in value)
    ):
        raise ValidationError(f"{label} tidak valid atau melebihi {maximum} karakter.")
    return value


def parse_profile(data: dict[str, Any]) -> ProfileData:
    name = _text(data.get("name", ""), "Nama perusahaan", 200, True)
    email = _text(data.get("email", ""), "Email", 254)
    if email:
        validate_email(email)
    phone = _text(data.get("phone", ""), "Telepon", 40)
    if phone and (not re.fullmatch(r"[+0-9() .-]+", phone) or not 7 <= len(re.sub(r"\D", "", phone)) <= 20):
        raise ValidationError(
            "Telepon harus berisi 7–20 digit dengan tanda +, spasi, kurung, titik atau strip."
        )
    billing = _text(data.get("billing_address", ""), "Alamat penagihan", 2000, multiline=True)
    shipping = _text(data.get("shipping_address", ""), "Alamat pengiriman", 2000, multiline=True)
    country = _text(data.get("country", ""), "Negara", 80, True)
    if len(country) < 2 or not all(ch.isalpha() or ch in " .'-()" for ch in country):
        raise ValidationError("Negara harus berupa nama negara, 2–80 karakter.")
    tax = _text(data.get("tax_number", ""), "NPWP", 32)
    if tax:
        if not re.fullmatch(r"[0-9 .-]+", tax):
            raise ValidationError("NPWP lokal hanya menerima digit, spasi, titik atau strip.")
        tax = re.sub(r"\D", "", tax)
        if len(tax) not in {15, 16}:
            raise ValidationError(
                "NPWP harus kosong atau berisi 15/16 digit; tidak divalidasi ke layanan pajak."
            )
    return ProfileData(name, email, phone, billing, shipping, country, tax)


def validate_logo(content: bytes) -> LogoData:
    if not isinstance(content, bytes) or not 1 <= len(content) <= MAX_LOGO_BYTES:
        raise ValidationError("Logo wajib 1 byte sampai 1 MiB.")
    from PIL import Image, ImageOps, UnidentifiedImageError

    Image.MAX_IMAGE_PIXELS = 9_000_000
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as source:
                format_ = source.format
                if (
                    format_ not in {"PNG", "JPEG"}
                    or not 1 <= source.width <= 3000
                    or not 1 <= source.height <= 3000
                    or source.width * source.height > 9_000_000
                    or getattr(source, "n_frames", 1) != 1
                ):
                    raise ValidationError(
                        "Logo hanya PNG/JPEG statis dengan lebar dan tinggi maksimal 3000 piksel."
                    )
                source.verify()
            with Image.open(io.BytesIO(content)) as source:
                source.load()
                image = ImageOps.exif_transpose(source)
                image = image.convert(
                    "RGBA"
                    if format_ == "PNG" and ("A" in image.getbands() or "transparency" in image.info)
                    else "RGB"
                )
                output = io.BytesIO()
                image.save(
                    output, format=format_, **({"quality": 90, "optimize": True} if format_ == "JPEG" else {})
                )
                sanitized = output.getvalue()
                if len(sanitized) > MAX_LOGO_BYTES:
                    raise ValidationError("Logo setelah dibersihkan melebihi 1 MiB; perkecil gambar dahulu.")
                return LogoData(
                    sanitized, "image/png" if format_ == "PNG" else "image/jpeg", image.width, image.height
                )
    except (
        UnidentifiedImageError,
        SyntaxError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise ValidationError("Logo rusak atau bukan gambar PNG/JPEG yang aman.") from None


def profile_snapshot(company: Company) -> dict[str, Any]:
    profile = CompanyProfile.objects.filter(company=company).select_related("logo").first()
    if not profile:
        return {
            **asdict(ProfileData(company.name, "", "", "", "", "Indonesia", "")),
            "revision": 0,
            "logo_id": None,
        }
    return {
        **{field: getattr(profile, field) for field in ProfileData.__dataclass_fields__},
        "revision": profile.revision,
        "logo_id": str(profile.logo_id) if profile.logo_id else None,
    }


def save_profile(
    user,
    company_id,
    data: dict[str, Any],
    key: str,
    revision: int,
    logo: LogoData | None = None,
    remove_logo: bool = False,
):
    fields = parse_profile(data)
    if logo:
        logo = validate_logo(logo.content)
    if (
        not isinstance(key, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{16,100}", key)
        or type(revision) is not int
        or revision < 0
        or (remove_logo and logo)
    ):
        raise ValidationError("Revisi/kunci form/aksi logo tidak valid.")
    payload = {
        **asdict(fields),
        "revision": revision,
        "logo": logo.digest if logo else "remove" if remove_logo else "keep",
    }
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company_id)
        authorize_profile(user, company.pk, True)
        previous = CompanyProfileVersion.objects.filter(company=company, actor=user, key=key).first()
        if previous:
            if previous.request_hash != digest:
                raise ValidationError("Kunci form sudah digunakan untuk perubahan berbeda.")
            return previous
        profile, _ = CompanyProfile.objects.get_or_create(company=company, defaults={"name": company.name})
        if revision != profile.revision:
            raise ValidationError(
                "Profil telah berubah. Muat ulang sebelum menyimpan; perubahan ini belum ditulis."
            )
        for field, value in asdict(fields).items():
            setattr(profile, field, value)
        if remove_logo:
            profile.logo = None
        elif logo:
            profile.logo = CompanyLogo.objects.create(
                company=company,
                content=logo.content,
                content_type=logo.content_type,
                sha256=logo.digest,
                byte_length=len(logo.content),
                width=logo.width,
                height=logo.height,
                created_by=user,
            )
        profile.revision += 1
        profile.updated_at = timezone.now()
        profile.full_clean()
        profile.save()
        company.name = fields.name
        company.save(update_fields=["name"])
        snapshot = profile_snapshot(company)
        version = CompanyProfileVersion.objects.create(
            company=company,
            revision=profile.revision,
            snapshot=snapshot,
            logo=profile.logo,
            actor=user,
            key=key,
            request_hash=digest,
        )
        AuditEvent.objects.create(
            actor=user,
            company=company,
            action="native.company.profile.updated",
            payload={
                "version_id": str(version.id),
                "revision": profile.revision,
                "logo_sha256": profile.logo.sha256 if profile.logo else None,
            },
        )
        return version


def projection_payload(company: Company) -> dict[str, Any]:
    """Trusted ORM -> company-local ledger projection; never uses HTTP values."""
    profile = CompanyProfile.objects.filter(company=company).select_related("logo").first()
    if not profile:
        return {
            "company_id": str(company.pk),
            **asdict(ProfileData(company.name, "", "", "", "", "Indonesia", "")),
            "revision": 0,
            "profile_version_id": None,
            "logo_id": None,
        }
    version = CompanyProfileVersion.objects.filter(company=company, revision=profile.revision).first()
    if not version:
        raise AccessDenied("Versi profil perusahaan tidak tersedia.")
    data = {
        "company_id": str(company.pk),
        **{field: getattr(profile, field) for field in ProfileData.__dataclass_fields__},
        "revision": profile.revision,
        "profile_version_id": str(version.pk),
        "logo_id": str(profile.logo_id) if profile.logo_id else None,
    }
    if profile.logo:
        logo = profile.logo
        data.update(
            logo_sha256=logo.sha256,
            logo_content_type=logo.content_type,
            logo_bytes=bytes(logo.content),
            logo_width=logo.width,
            logo_height=logo.height,
        )
    return data
