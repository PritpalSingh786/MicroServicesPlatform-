import os
import graphene
from django.conf import settings


class UploadType(graphene.ObjectType):
    id = graphene.String()
    user_id = graphene.String()
    title = graphene.String()
    description = graphene.String()
    images = graphene.List(graphene.String)
    # NEW: frontend queries `imageUrls` (graphene camelCases image_urls -> imageUrls)
    image_urls = graphene.List(graphene.String)
    created_at = graphene.DateTime()

    def resolve_id(self, info):
        return str(self.id)

    def resolve_user_id(self, info):
        return self.user_id

    def resolve_title(self, info):
        return self.title

    def resolve_description(self, info):
        return self.description

    def resolve_images(self, info):
        return self.images

    def resolve_image_urls(self, info):
        # Browser ko blog_service ka public URL chahiye (frontend :9000 par hai,
        # isliye relative /media/... wahin dhoondhta hai aur image toot jaati hai)
        base = os.getenv('PUBLIC_MEDIA_BASE_URL', 'http://localhost:9003').rstrip('/')
        media_url = settings.MEDIA_URL.rstrip('/')
        return [f"{base}{media_url}/{str(p).lstrip('/')}" for p in (self.images or [])]

    def resolve_created_at(self, info):
        return self.created_at