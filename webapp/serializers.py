class BaseMapSerializer:
    """Small Django-only serializer analogue for JsonResponse payloads."""

    def __init__(self, instance, many=False, context=None):
        self.instance = instance
        self.many = many
        self.context = context or {}

    @property
    def data(self):
        if self.many:
            return [self.to_representation(obj) for obj in self.instance]
        return self.to_representation(self.instance)

    def to_representation(self, obj):
        return {
            "id": obj.id,
            "lat": obj.latitude,
            "lng": obj.longitude,
        }


class UserMapPointSerializer(BaseMapSerializer):
    def to_representation(self, obj):
        data = super().to_representation(obj)
        data["username"] = obj.username
        return data


class BookMapPointSerializer(BaseMapSerializer):
    def to_representation(self, obj):
        data = super().to_representation(obj)
        data["title"] = obj.title
        data["author"] = obj.author
        data["owner_id"] = obj.owner_id
        data["owner_username"] = obj.owner.username if obj.owner_id else ""
        return data


class NearbyUserSerializer(UserMapPointSerializer):
    def to_representation(self, obj):
        data = super().to_representation(obj)
        data["distance"] = self.context.get("distances", {}).get(obj.id)
        return data


class NearbyBookSerializer(BookMapPointSerializer):
    def to_representation(self, obj):
        data = super().to_representation(obj)
        data["distance"] = self.context.get("distances", {}).get(obj.id)
        return data
