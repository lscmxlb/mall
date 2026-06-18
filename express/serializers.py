from rest_framework import serializers
from .models import Express


class ExpressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Express
        fields = '__all__'
