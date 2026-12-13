from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id", "journey", "passenger", "seats_requested",
        "status", "estimated_contribution_total", "requested_at",
    )
    list_filter = ("status", "requested_at")
    search_fields = (
        "passenger__email", "passenger__phone",
        "journey__origin_name", "journey__destination_name",
    )
    readonly_fields = (
        "journey", "passenger", "seats_requested", "request_message",
        "driver_response", "status", "estimated_contribution_per_passenger",
        "estimated_contribution_total", "requested_at", "updated_at",
        "responded_at", "cancelled_at", "cancelled_by",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


from .models import BookingCancellationSettlement, BookingDispute, BookingRating, BookingRouteSegment


@admin.register(BookingRouteSegment)
class BookingRouteSegmentAdmin(admin.ModelAdmin):
    list_display = ("booking", "pickup_name", "dropoff_name", "segment_distance_km", "nearby_points_approved")
    list_filter = ("pickup_source", "dropoff_source", "nearby_points_approved")
    search_fields = ("booking__passenger__email", "pickup_name", "dropoff_name")
    readonly_fields = [field.name for field in BookingRouteSegment._meta.fields]


@admin.register(BookingRating)
class BookingRatingAdmin(admin.ModelAdmin):
    list_display = ("booking", "reviewer", "reviewee", "stars", "created_at")
    list_filter = ("stars", "created_at")
    search_fields = ("reviewer__email", "reviewee__email", "comment")
    readonly_fields = [field.name for field in BookingRating._meta.fields]


@admin.register(BookingDispute)
class BookingDisputeAdmin(admin.ModelAdmin):
    list_display = ("id", "booking", "opened_by", "category", "status", "created_at")
    list_filter = ("status", "category", "created_at")
    search_fields = ("opened_by__email", "booking__passenger__email", "description")
    readonly_fields = ("booking", "opened_by", "category", "description", "created_at")

    def save_model(self, request, obj, form, change):
        if obj.status == BookingDispute.Status.RESOLVED:
            from django.utils import timezone
            obj.resolved_by = request.user
            if not obj.resolved_at:
                obj.resolved_at = timezone.now()
        super().save_model(request, obj, form, change)


@admin.register(BookingCancellationSettlement)
class BookingCancellationSettlementAdmin(admin.ModelAdmin):
    list_display = ("booking", "amount_paid", "refund_amount", "retained_amount", "refund_status", "created_at")
    list_filter = ("refund_status", "retained_allocation_status", "created_at")
    search_fields = ("booking__passenger__email", "provider_refund_id")
    readonly_fields = (
        "booking", "cancelled_by", "amount_paid", "refund_percent",
        "refund_amount", "retained_amount", "provider_refund_id",
        "refund_status", "reason", "created_at",
    )

    def save_model(self, request, obj, form, change):
        if (obj.driver_retained_amount is None) != (obj.platform_retained_amount is None):
            from django.core.exceptions import ValidationError
            raise ValidationError("Enter both driver and platform retained allocations, or leave both blank.")
        if obj.driver_retained_amount is not None and obj.platform_retained_amount is not None:
            if obj.driver_retained_amount + obj.platform_retained_amount != obj.retained_amount:
                from django.core.exceptions import ValidationError
                raise ValidationError("Driver and platform allocations must add up to the retained amount.")
            obj.retained_allocation_status = "allocated"
        else:
            obj.retained_allocation_status = "pending_policy"
        super().save_model(request, obj, form, change)
