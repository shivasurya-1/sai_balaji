"""FILE_STORAGE='s3': uploads go to an S3-compatible store; private files only ever get expiring presigned links."""
from __future__ import annotations

from unittest import mock

from django.core.files.base import ContentFile
from django.test import SimpleTestCase, override_settings

from core import storage_s3
from core.storage import AuthenticatedImageKitStorage, ImageKitStorage, StorageUnavailable, get_signed_url

S3 = dict(
    FILE_STORAGE='s3', S3_ENDPOINT_URL='https://files.example.com', S3_REGION='garage', S3_ACCESS_KEY='test-access',
    S3_SECRET_KEY='test-secret', S3_PRIVATE_BUCKET='hrms-private', S3_PUBLIC_BUCKET='hrms-public',
    S3_PUBLIC_BASE_URL='https://public.example.com/',
)


class _FakeS3:
    def __init__(self):
        self.objects: dict = {}

    def put_object(self, *, Bucket, Key, Body, ContentType):
        self.objects[(Bucket, Key)] = (Body, ContentType)

    def get_object(self, *, Bucket, Key):
        return {'Body': ContentFile(self.objects[(Bucket, Key)][0])}

    def head_object(self, *, Bucket, Key):
        return {'ContentLength': len(self.objects[(Bucket, Key)][0])}

    def delete_object(self, *, Bucket, Key):
        self.objects.pop((Bucket, Key), None)

    def generate_presigned_url(self, operation, *, Params, ExpiresIn):
        return f'https://files.example.com/{Params["Bucket"]}/{Params["Key"]}?X-Amz-Expires={ExpiresIn}'


@override_settings(**S3)
class S3StorageTests(SimpleTestCase):
    def setUp(self):
        self.fake = _FakeS3()
        patcher = mock.patch.object(storage_s3, '_get_client', return_value=self.fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_private_document_goes_to_the_private_bucket_and_only_gets_an_expiring_link(self):
        storage = AuthenticatedImageKitStorage()
        name = storage.save('documents/2026/12/pan.pdf', ContentFile(b'%PDF-1.4 test'))
        self.assertTrue(name.startswith('documents/2026/12/pan_') and name.endswith('.pdf'))
        self.assertIn(('hrms-private', name), self.fake.objects)
        self.assertEqual(self.fake.objects[('hrms-private', name)][1], 'application/pdf')
        url = storage.url(name)
        self.assertIn('X-Amz-Expires=7200', url)
        self.assertIn('hrms-private', get_signed_url(name, ttl=60))

    def test_a_profile_photo_goes_to_the_public_bucket_with_a_permanent_url(self):
        storage = ImageKitStorage()
        name = storage.save('profile_photos/u1/photo.png', ContentFile(b'png'))
        self.assertIn(('hrms-public', name), self.fake.objects)
        self.assertEqual(storage.url(name), f'https://public.example.com/{name}')

    def test_two_uploads_with_the_same_name_never_overwrite_each_other(self):
        storage = AuthenticatedImageKitStorage()
        first = storage.save('leave/doc.pdf', ContentFile(b'one'))
        second = storage.save('leave/doc.pdf', ContentFile(b'two'))
        self.assertNotEqual(first, second)

    def test_read_size_and_delete(self):
        storage = AuthenticatedImageKitStorage()
        name = storage.save('expenses/bill.jpg', ContentFile(b'12345'))
        self.assertEqual(storage.size(name), 5)
        with storage.open(name) as handle:
            self.assertEqual(handle.read(), b'12345')
        storage.delete(name)
        self.assertNotIn(('hrms-private', name), self.fake.objects)

    def test_an_unreachable_store_reports_storage_unavailable(self):
        from botocore.exceptions import EndpointConnectionError

        with mock.patch.object(self.fake, 'put_object', side_effect=EndpointConnectionError(endpoint_url='https://files.example.com')):
            with self.assertRaises(StorageUnavailable):
                AuthenticatedImageKitStorage().save('documents/x.pdf', ContentFile(b'x'))
