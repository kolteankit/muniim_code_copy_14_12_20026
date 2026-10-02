import logging
from ..models import PlatformAuditLog, AuditCategory, AuditOutcome, RiskLevel

logger = logging.getLogger(__name__)


class AuditService:
    @staticmethod
    def get_client_ip(request):
        if not request:
            return None
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')

    @classmethod
    def log(
        cls,
        action: str,
        category: str = AuditCategory.ADMIN,
        outcome: str = AuditOutcome.SUCCESS,
        risk_level: str = RiskLevel.LOW,
        actor=None,
        target_type: str = "System",
        target_id: str = None,
        business=None,
        reason: str = "",
        before_state: dict = None,
        after_state: dict = None,
        request=None,
    ) -> PlatformAuditLog:
        """
        Records an append-only audit log entry for any platform action.
        """
        actor_email = "system@muniim.internal"
        actor_role = "SYSTEM"
        
        if actor:
            actor_email = getattr(actor, 'email', str(actor))
            actor_role = getattr(actor, 'role', '')
        elif request and hasattr(request, 'admin') and request.admin:
            actor = request.admin
            actor_email = actor.email
            actor_role = actor.role

        ip_address = cls.get_client_ip(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '') if request else ''

        try:
            log_entry = PlatformAuditLog.objects.create(
                actor=actor if hasattr(actor, 'id') else None,
                actor_email=actor_email,
                actor_role=actor_role,
                category=category,
                action=action,
                outcome=outcome,
                risk_level=risk_level,
                target_type=target_type,
                target_id=str(target_id) if target_id else None,
                business=business,
                reason=reason or "",
                before_state=before_state,
                after_state=after_state,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            return log_entry
        except Exception as e:
            logger.error(f"Failed to record platform audit log for {action}: {e}", exc_info=True)
            return None
