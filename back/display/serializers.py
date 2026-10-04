from rest_framework import serializers
from .models import Slide, Navigation, QuickNav


class SlideSerializer(serializers.ModelSerializer):
    class Meta:
        model = Slide
        fields = '__all__'


class NavigationSerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()

    class Meta:
        model = Navigation
        fields = '__all__'

    def get_children(self, obj):
        if hasattr(obj, 'children_list'):
            return NavigationSerializer(obj.children_list, many=True).data
        return []


class QuickNavSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuickNav
        fields = '__all__'
