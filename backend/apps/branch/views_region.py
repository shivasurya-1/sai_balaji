"""
Regions: Head Office -> Region -> Branch.

GET/POST   /branch/regions/        list (branches.view) / add (regions.manage)
GET/PATCH  /branch/regions/<id>/   one region / edit it (regions.manage)
"""
import logging

from django.db.models import Count
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog
from apps.branch.models import Region
from apps.branch.serializers import RegionSerializer
from core.pagination import paginate, paginated_data
from core.permissions import has_perm as _has_perm
from core.responses import error, first_error, get_client_ip, success

logger = logging.getLogger(__name__)

_DENIED = 'You do not have permission to perform this action.'


def _regions():
    return Region.objects.annotate(branch_count=Count('branches'))


class RegionListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not (_has_perm(request.user, 'branches.view') or _has_perm(request.user, 'regions.manage')):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        regions = _regions()
        if request.query_params.get('active') == 'true':
            regions = regions.filter(is_active=True)
        page_obj, paginator = paginate(regions, request)
        return success('Regions retrieved.', paginated_data(paginator, page_obj, RegionSerializer(page_obj.object_list, many=True).data))

    def post(self, request):
        if not _has_perm(request.user, 'regions.manage'):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        serializer = RegionSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        region = serializer.save()
        AuditLog.objects.create(
            user=request.user, action='region_created', module='branches', object_id=str(region.id),
            changes={'code': region.code, 'name': region.name}, ip_address=get_client_ip(request),
        )
        return success('Region added.', RegionSerializer(region).data, http_status=status.HTTP_201_CREATED)


class RegionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        if not (_has_perm(request.user, 'branches.view') or _has_perm(request.user, 'regions.manage')):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        region = _regions().filter(pk=pk).first()
        if region is None:
            return error('Region not found.', http_status=status.HTTP_404_NOT_FOUND)
        return success('Region retrieved.', RegionSerializer(region).data)

    def patch(self, request, pk):
        if not _has_perm(request.user, 'regions.manage'):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        region = _regions().filter(pk=pk).first()
        if region is None:
            return error('Region not found.', http_status=status.HTTP_404_NOT_FOUND)
        before = {'code': region.code, 'name': region.name, 'is_active': region.is_active}
        serializer = RegionSerializer(region, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        if serializer.validated_data.get('is_active') is False and region.branches.exists():
            return error('Move this region\'s branches to another region before deactivating it.')
        serializer.save()
        after = {'code': region.code, 'name': region.name, 'is_active': region.is_active}
        AuditLog.objects.create(
            user=request.user, action='region_updated', module='branches', object_id=str(region.id),
            changes={'before': before, 'after': after}, ip_address=get_client_ip(request),
        )
        return success('Region updated.', RegionSerializer(_regions().get(pk=region.pk)).data)
