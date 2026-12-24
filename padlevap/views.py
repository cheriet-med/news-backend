from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import *
from .serializers import *
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework import mixins
from rest_framework import generics
from rest_framework import status
from django.http import Http404
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from django.template.loader import render_to_string
from .models import Banner
from django.utils import timezone
from rest_framework.permissions import SAFE_METHODS, IsAdminUser
from rest_framework.filters import SearchFilter
from django_filters.rest_framework import DjangoFilterBackend

from django.views.generic import TemplateView
from django.core.mail import send_mail
from django.template.loader import render_to_string
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from .models import Offer
from .serializers import OfferSerializer
from .tasks import send_second_email

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from .utils import *

from .tasks import *
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from .utils import *
from datetime import timedelta




class Index(APIView):
    def get(self, request):
        return HttpResponse('Loading ...')

        
class OfferGlobal(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Offer.objects.all()
    serializer_class = OfferSerializer
    filter_backends = [SearchFilter]
    search_fields = ['name']

    def get_queryset(self):
        return Offer.objects.all()

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset


    def post(self, request, *args, **kwargs):
        # Extract data from the request
        nam = request.data.get('name')
        em = request.data.get('email')
        l = request.data.get('language')
        da = request.data.get('date')
        ti = request.data.get('time')

        # Create a dictionary with the data
        data = {
            'name': nam,
            'email': em,
            'language': l,
            'date': da,
            'time': ti,
        }

        # Validate and save the data using the serializer
        serializer = OfferSerializer(data=data)
        if serializer.is_valid():
            serializer.save()

            # Determine the subject and HTML template based on the language
            if l == 'en':
                subject = 'Your Free Book is Here – Grab Your Copy Now!'
                html_message = render_to_string('padlevap/en.html', data)
            elif l == 'fr':
                subject = 'Votre livre gratuit est ici – Téléchargez votre exemplaire maintenant !'
                html_message = render_to_string('padlevap/fr.html', data)
            elif l == 'ar':
                subject = 'كتابك المجاني هنا – احصل على نسختك الآن!'
                html_message = render_to_string('padlevap/ar.html', data)
            elif l == 'de':
                subject = 'Ihr kostenloses Buch ist da – Holen Sie sich jetzt Ihr Exemplar!'
                html_message = render_to_string('padlevap/de.html', data)
            elif l == 'es':
                subject = 'Tu libro gratis está aquí – ¡Consigue tu copia ahora!'
                html_message = render_to_string('padlevap/es.html', data)
            elif l == 'it':
                subject = 'Il tuo libro gratuito è qui – Scarica la tua copia ora!'
                html_message = render_to_string('padlevap/it.html', data)
            elif l == 'nl':
                subject = 'Je gratis boek is hier – Download nu je exemplaar!'
                html_message = render_to_string('padlevap/nl.html', data)
            elif l == 'pt':
                subject = 'Seu Livro Grátis Está Aqui – Baixe Sua Cópia Agora!'
                html_message = render_to_string('padlevap/pt.html', data)
            elif l == 'ru':
                subject = 'Ваша бесплатная книга здесь – получите свою копию прямо сейчас!'
                html_message = render_to_string('padlevap/ru.html', data)
            else:
                subject = 'Din gratis bok är här – hämta din kopia nu!'
                html_message = render_to_string('padlevap/sv.html', data)


            # Send the first email once
            plain_message = html_message
            from_email = 'Padlev <contact@padlev.com>'
            to = em

            send_mail(subject, plain_message, from_email, [to], html_message=html_message)

            # Schedule the follow-up emails via django-celery-beat instead of
            # apply_async(eta=...). This avoids the Redis visibility_timeout
            # redelivery bug that was causing duplicate sends, and survives
            # worker restarts since the schedule lives in Postgres, not in a
            # worker's in-memory queue.
            try:
                now = timezone.now()  # timezone-aware, required since USE_TZ = True

                eta1 = now + timedelta(hours=24)
                schedule_email('send_third_email', data, l, eta1)
                print(f"✅ First email sent and third email scheduled for {eta1}")

                eta2 = now + timedelta(hours=48)
                schedule_email('send_fourth_email', data, l, eta2)
                print(f"✅ First email sent and fourth email scheduled for {eta2}")

                eta3 = now + timedelta(hours=72)
                schedule_email('send_fifth_email', data, l, eta3)
                print(f"✅ First email sent and fifth email scheduled for {eta3}")

                eta4 = now + timedelta(hours=96)
                schedule_email('send_sixth_email', data, l, eta4)
                print(f"✅ First email sent and sixth email scheduled for {eta4}")
            except Exception as e:
                print(f"❌ Error in email scheduling: {e}")
                # Still return success for the API call
                # You may want to handle this differently

            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def get(self, request, format=None):
            snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
            serializer = OfferSerializer(snippets, many=True)
            return Response(serializer.data)




class Offerid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return Offer.objects.get(pk=pk)
        except Offer.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = OfferSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = OfferSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


        snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
        serializer = OfferSerializer(snippets, many=True)
        return Response(serializer.data)


#news letter endpoint

class NewsLetterPostGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = NewsLetter.objects.all()
                serializer_class = NewsLetterSerializer

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = NewsLetter.objects.all().order_by('-id')
                    serializer = NewsLetterSerializer(snippets, many=True)
                    return Response(serializer.data)



class Newsletterid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return NewsLetter.objects.get(pk=pk)
        except NewsLetter.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = NewsLetterSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = NewsLetterSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)





#email letter endpoint

class EmailLetterPostGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = EmailLetter.objects.all()
                serializer_class = EmailLetterSerializer

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = EmailLetter.objects.all().order_by('-id')
                    serializer = EmailLetterSerializer(snippets, many=True)
                    return Response(serializer.data)


class EmailLetterid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return EmailLetter.objects.get(pk=pk)
        except EmailLetter.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = EmailLetterSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = EmailLetterSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)







# show user

class UserDetailsView(APIView):
    authentication_classes = [JWTAuthentication, TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        user_data = {
            "email": user.email,
            "id": user.id,
            "is_active": user.is_active,
            "is_staff": user.is_staff,
            "is_superuser": user.is_superuser,
            "full_name": user.full_name,
            "address_line_1": user.address_line_1,
            "address_line_2": user.address_line_2,
            "city": user.city,
            "state": user.state,
            "postalCode": user.postalCode,
            "countryCode": user.countryCode,
            "phoneNumber": user.phoneNumber,
        }
        return Response(user_data)





# Post get and post

class PostGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = Post.objects.all()
                serializer_class = PostSerializer
                filter_backends = [SearchFilter]
                search_fields = ['user','category','title_en','title_ar','title_de','title_es','title_fr','title_it','title_nl','title_pt','title_ru','title_sv',
                'url_en','url_ar','url_de','url_es','url_fr','url_it','url_nl','url_pt','url_ru','url_sv',
                 'description_en', 'description_ar','description_de','description_es','description_fr','description_it','description_nl','description_pt','description_ru','description_sv',
                 'content_en','content_ar','content_de','content_es','content_fr','content_it','content_nl','content_pt','content_ru','content_sv']

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = PostSerializer(snippets, many=True)
                    return Response(serializer.data)



class Postid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return Post.objects.get(pk=pk)
        except Post.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = PostSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = PostSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)



#post evinov

class PostEvGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = PostEv.objects.all()
                serializer_class = PostEvSerializer
                filter_backends = [SearchFilter]
                search_fields = ['user','title_en','title_ar','title_de','title_es','title_fr','title_it','title_nl','title_pt','title_ru','title_sv',
                'url_en','url_ar','url_de','url_es','url_fr','url_it','url_nl','url_pt','url_ru','url_sv',
                 'description_en', 'description_ar','description_de','description_es','description_fr','description_it','description_nl','description_pt','description_ru','description_sv',
                 'content_en','content_ar','content_de','content_es','content_fr','content_it','content_nl','content_pt','content_ru','content_sv']

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = PostEvSerializer(snippets, many=True)
                    return Response(serializer.data)



class PostEvid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return PostEv.objects.get(pk=pk)
        except PostEv.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = PostEvSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = PostEvSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)



# products
from rest_framework import filters

class ProductGlobal(mixins.ListModelMixin,
                    mixins.CreateModelMixin,
                    generics.GenericAPIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter] # Ensure this is correct
    #filterset_fields = ['category']  # Exact match filtering
    filterset_fields = {
        'category': ['in'],  # Allows searching multiple names
    }
  
    search_fields = [
        'title_en', 'title_ar', 'title_de', 'title_es', 'title_fr', 'title_it', 
        'title_nl', 'title_pt', 'title_ru', 'title_sv',
        'url_en', 'url_ar', 'url_de', 'url_es', 'url_fr', 'url_it', 'url_nl', 'url_pt', 'url_ru', 'url_sv',
        'content_en','content_ar','content_de','content_es','content_fr','content_it','content_nl','content_pt','content_ru','content_sv'
    ]  # Removed category, new_price, stock

    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)

    def get(self, request, format=None):
        filtered_queryset = self.filter_queryset(self.get_queryset().order_by('?'))
        serializer = ProductSerializer(filtered_queryset, many=True)
        return Response(serializer.data)



class Productid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return Product.objects.get(pk=pk)
        except Product.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = ProductSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = ProductSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)









# product images
class ProductImageGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = ProductImage.objects.all()
                serializer_class = ProductImagesSerializer
                filter_backends = [SearchFilter]
                search_fields = ['images']

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = ProductImagesSerializer(snippets, many=True)
                    return Response(serializer.data)



class ProductImageid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return ProductImage.objects.get(pk=pk)
        except ProductImage.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = ProductImagesSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = ProductImagesSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)








# product images variation
class ProductImageVariationGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = ProductImageVariation.objects.all()
                serializer_class = ProductImagesVariantionSerializer
                filter_backends = [DjangoFilterBackend, SearchFilter]
                filterset_fields = ['product']  # Specify the fields to filter by
                #search_fields = ['product', 'color']  # Add other fields if needed


                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = ProductImagesVariantionSerializer(snippets, many=True)
                    return Response(serializer.data)




class ProductImageVariationid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return ProductImageVariation.objects.get(pk=pk)
        except ProductImageVariation.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = ProductImagesVariantionSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = ProductImagesVariantionSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)








# product size variation
class ProductSizeVariationGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = SizeVariation.objects.all()
                serializer_class = SizeVariationSerializer
                filter_backends = [DjangoFilterBackend, SearchFilter]
                filterset_fields = ['product']  # Specify the fields to filter by
                #search_fields = ['product_id']  # Add other fields if needed

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = SizeVariationSerializer(snippets, many=True)
                    return Response(serializer.data)



class ProductSizeVariationid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return SizeVariation.objects.get(pk=pk)
        except SizeVariation.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = SizeVariationSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = SizeVariationSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)











# product reviews
class ProductReviewsGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = ProductReview.objects.all()
                serializer_class = ProductReviewSerializer
                filter_backends = [DjangoFilterBackend, SearchFilter]
                filterset_fields = ['product', 'user']  # Specify the fields to filter by

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = ProductReviewSerializer(snippets, many=True)
                    return Response(serializer.data)



class ProductReviewsid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return ProductReview.objects.get(pk=pk)
        except ProductReview.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = ProductReviewSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = ProductReviewSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)











# reviews images
class ReviewsImageGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = RviewsImage.objects.all()
                serializer_class = RviewsImageSerializer
                filter_backends = [SearchFilter]
                search_fields = ['Reviews_image']

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = RviewsImageSerializer(snippets, many=True)
                    return Response(serializer.data)



class ReviewsImageid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return RviewsImage.objects.get(pk=pk)
        except RviewsImage.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = RviewsImageSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = RviewsImageSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)








# order
class OrderGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = Order.objects.all()
                serializer_class = OrderSerializer
                filter_backends = [DjangoFilterBackend, SearchFilter]
                filterset_fields = ['status', 'product', 'user']  # Specify the fields to filter by
                #search_fields = ['orders']

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = OrderSerializer(snippets, many=True)
                    return Response(serializer.data)



class Orderid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = OrderSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = OrderSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)







# user informations
class UserGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = UserAccount.objects.all()
                serializer_class = EmailUserSearchSerializer
                filter_backends = [DjangoFilterBackend, SearchFilter] # Ensure this is c
                filterset_fields = ['email']  # Exact match filtering
           
                #search_fields = ['email']

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)


                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = EmailUserSearchSerializer(snippets, many=True)
                    return Response(serializer.data)





# user informations
class InformationsGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = UserAccount.objects.all()
                serializer_class = InformationsSerializer
                filter_backends = [SearchFilter]
                search_fields = ['full_name']

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)


                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = InformationsSerializer(snippets, many=True)
                    return Response(serializer.data)




class InformationsId(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return UserAccount.objects.get(pk=pk)
        except UserAccount.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = InformationsSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = InformationsSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = InformationsSerializer(snippet, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)











class SendEmailGlobal(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = SendEmailForPassword.objects.all()
    serializer_class = SendEmailForPasswordSerializer
    filter_backends = [SearchFilter]
    search_fields = ['name']

    def get_queryset(self):
        return SendEmailForPassword.objects.all()

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def post(self, request, *args, **kwargs):
        # Extract data from the request
        nam = request.data.get('name')
        em = request.data.get('email')
        ps = request.data.get('password')
        l = request.data.get('language')
        da = request.data.get('date')
        ti = request.data.get('time')

        # Create a dictionary with the data
        data = {
            'name': nam,
            'password': ps,
            'email': em,
            'language': l,
            'date': da,
            'time': ti,
        }

        # Validate and save the data using the serializer
        serializer = SendEmailForPasswordSerializer(data=data)
        if serializer.is_valid():
            serializer.save()

            # Determine the subject and HTML template based on the language
            if l == 'en':
                subject = 'Your Padlev Journey Starts Now!'
                html_message = render_to_string('createaccount/password_en.html', data)
            elif l == 'fr':
                subject = 'Votre aventure Padlev commence maintenant !'
                html_message = render_to_string('createaccount/password_fr.html', data)
            elif l == 'ar':
                subject = 'تبدأ رحلتك مع بادليف الآن!'
                html_message = render_to_string('createaccount/password_ar.html', data)
            elif l == 'de':
                subject = 'Deine Padlev-Reise beginnt jetzt!'
                html_message = render_to_string('createaccount/password_de.html', data)
            elif l == 'es':
                subject = '¡Tu viaje Padlev comienza ahora!'
                html_message = render_to_string('createaccount/password_es.html', data)
            elif l == 'it':
                subject = 'Il tuo viaggio Padlev inizia ora!'
                html_message = render_to_string('createaccount/password_it.html', data)
            elif l == 'nl':
                subject = 'Jouw Padlev-reis begint nu!'
                html_message = render_to_string('createaccount/password_nl.html', data)
            elif l == 'pt':
                subject = 'Sua jornada Padlev começa agora!'
                html_message = render_to_string('createaccount/password_pt.html', data)
            elif l == 'ru':
                subject = 'Ваше путешествие с Padlev начинается сейчас!'
                html_message = render_to_string('createaccount/password_ru.html', data)
            else:
                subject = 'Din Padlev-resa börjar nu!'
                html_message = render_to_string('createaccount/password_sv.html', data)

             # Send the email
            plain_message = html_message
            from_email = 'Padlev <contact@padlev.com>'
            to = em

            send_mail(subject, plain_message, from_email, [to], html_message=html_message)

   

            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def get(self, request, format=None):
        snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
        serializer = SendEmailForPasswordSerializer(snippets, many=True)
        return Response(serializer.data)















class SendEmailCreateOrders(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = SendEmailCreateOrder.objects.all()
    serializer_class = SendEmailCreateOrderSerializer
    filter_backends = [SearchFilter]
    search_fields = ['name']

    def get_queryset(self):
        return SendEmailCreateOrder.objects.all()

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def post(self, request, *args, **kwargs):
        # Extract data from the request
        nam = request.data.get('name')
        em = request.data.get('email')
        ps = request.data.get('OrderID')
        l = request.data.get('language')
        da = request.data.get('date_time')

        # Create a dictionary with the data
        data = {
            'name': nam,
            'OrderID': ps,
            'email': em,
            'language': l,
            'date_time': da,
        }

        # Validate and save the data using the serializer
        serializer = SendEmailCreateOrderSerializer(data=data)
        if serializer.is_valid():
            serializer.save()

            # Determine the subject and HTML template based on the language
            if l == 'en':
                subject = 'New Order'
                html_message = render_to_string('createOrder/create.html', data)
            elif l == 'fr':
                subject = 'New Order'
                html_message = render_to_string('createOrder/create.html', data)
            elif l == 'ar':
                subject = 'New Order'
                html_message = render_to_string('createOrder/create.html', data)
            elif l == 'de':
                subject = 'New Order'
                html_message = render_to_string('createOrder/create.html', data)
            elif l == 'es':
                subject = 'New Order'
                html_message = render_to_string('createOrder/create.html', data)
            elif l == 'it':
                subject = 'New Order'
                html_message = render_to_string('createOrder/create.html', data)
            elif l == 'nl':
                subject = 'New Order'
                html_message = render_to_string('createOrder/create.html', data)
            elif l == 'pt':
                subject = 'New Order'
                html_message = render_to_string('createOrder/create.html', data)
            elif l == 'ru':
                subject = 'New Order'
                html_message = render_to_string('createOrder/create.html', data)
            else:
                subject = 'New Order'
                html_message = render_to_string('createOrder/create.html', data)

             # Send the email
            plain_message = html_message
            from_email = 'Padlev <contact@padlev.com>'
            to = em

            send_mail(subject, plain_message, from_email, [to], html_message=html_message)

      
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def get(self, request, format=None):
        snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
        serializer = SendEmailCreateOrderSerializer(snippets, many=True)
        return Response(serializer.data)













class SendEmailTrakinNumber(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = SendEmailTrakingNumber.objects.all()
    serializer_class = SendEmailTrakingNumberSerializer
    filter_backends = [SearchFilter]
    search_fields = ['name']

    def get_queryset(self):
        return SendEmailTrakingNumber.objects.all()

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def post(self, request, *args, **kwargs):
        # Extract data from the request
        nam = request.data.get('name')
        em = request.data.get('email')
        ps = request.data.get('trakingNumber')
        l = request.data.get('language')
        da = request.data.get('date_time')

        # Create a dictionary with the data
        data = {
            'name': nam,
            'trakingNumber': ps,
            'email': em,
            'language': l,
            'date_time': da,
        }

        # Validate and save the data using the serializer
        serializer = SendEmailTrakingNumberSerializer(data=data)
        if serializer.is_valid():
            serializer.save()

            # Determine the subject and HTML template based on the language
            if l == 'en':
                subject = 'Your Free Book is Here – Grab Your Copy Now!'
                html_message = render_to_string('padlevap/en.html', data)
            elif l == 'fr':
                subject = 'Votre livre gratuit est ici – Téléchargez votre exemplaire maintenant !'
                html_message = render_to_string('padlevap/fr.html', data)
            elif l == 'ar':
                subject = 'كتابك المجاني هنا – احصل على نسختك الآن!'
                html_message = render_to_string('padlevap/ar.html', data)
            elif l == 'de':
                subject = 'Ihr kostenloses Buch ist da – Holen Sie sich jetzt Ihr Exemplar!'
                html_message = render_to_string('padlevap/de.html', data)
            elif l == 'es':
                subject = 'Tu libro gratis está aquí – ¡Consigue tu copia ahora!'
                html_message = render_to_string('padlevap/es.html', data)
            elif l == 'it':
                subject = 'Il tuo libro gratuito è qui – Scarica la tua copia ora!'
                html_message = render_to_string('padlevap/it.html', data)
            elif l == 'nl':
                subject = 'Je gratis boek is hier – Download nu je exemplaar!'
                html_message = render_to_string('padlevap/nl.html', data)
            elif l == 'pt':
                subject = 'Seu Livro Grátis Está Aqui – Baixe Sua Cópia Agora!'
                html_message = render_to_string('padlevap/pt.html', data)
            elif l == 'ru':
                subject = 'Ваша бесплатная книга здесь – получите свою копию прямо сейчас!'
                html_message = render_to_string('padlevap/ru.html', data)
            else:
                subject = 'Din gratis bok är här – hämta din kopia nu!'
                html_message = render_to_string('padlevap/sv.html', data)

             # Send the email
            plain_message = html_message
            from_email = 'Padlev <contact@padlev.com>'
            to = em

            send_mail(subject, plain_message, from_email, [to], html_message=html_message)

          

            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def get(self, request, format=None):
        snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
        serializer = SendEmailTrakingNumberSerializer(snippets, many=True)
        return Response(serializer.data)

















# Return
class ReturnGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = Return.objects.all()
                serializer_class = ReturnSerializer
                filter_backends = [DjangoFilterBackend, SearchFilter]
                filterset_fields = ['user']  # Specify the fields to filter by

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = ReturnSerializer(snippets, many=True)
                    return Response(serializer.data)



class Returnid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return Return.objects.get(pk=pk)
        except Return.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = ReturnSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = ReturnSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)









# Feedback
class FeedbackGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = Feedback.objects.all()
                serializer_class = FeedbackSerializer
                filter_backends = [DjangoFilterBackend, SearchFilter]
                filterset_fields = ['user']  # Specify the fields to filter by

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = FeedbackSerializer(snippets, many=True)
                    return Response(serializer.data)



class Feedbackid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return Feedback.objects.get(pk=pk)
        except Feedback.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = FeedbackSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = FeedbackSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


















# Coupon
class CoponGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = Coupon.objects.all()
                serializer_class = CouponSerializer
                filter_backends = [DjangoFilterBackend, SearchFilter]
                filterset_fields = ['copon']  # Specify the fields to filter by

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = CouponSerializer(snippets, many=True)
                    return Response(serializer.data)



class Coponid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return Coupon.objects.get(pk=pk)
        except Coupon.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = CouponSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = CouponSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)






#now we generate cron jobs for send emails







class SubmitEmailView(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = ScheduledEmail.objects.all()
                serializer_class = EmailSerializer
                #filter_backends = [DjangoFilterBackend, SearchFilter]
                #filterset_fields = ['copon']  # Specify the fields to filter by

                #def post(self, request, *args, **kwargs):
                #    return self.create(request, *args, **kwargs)
                def post(self, request, *args, **kwargs):
                                
                    # Extract data from the request
                    nam = request.data.get('name')
                    em = request.data.get('email')
                    l = request.data.get('language')
                    

                    # Create a dictionary with the data
                    data = {
                        'name': nam,
                        'email': em,
                        'language': l,
                    }

                    # Validate and save the data using the serializer
                    serializer = EmailSerializer(data=data)
                    if serializer.is_valid():
                        serializer.save()

                        # Determine the subject and HTML template based on the language
                        if l == 'en':
                            subject = 'Your Free Book is Here – Grab Your Copy Now!'
                            html_message = render_to_string('padlevap/en.html', data)
                        elif l == 'fr':
                            subject = 'Votre livre gratuit est ici – Téléchargez votre exemplaire maintenant !'
                            html_message = render_to_string('padlevap/fr.html', data)
                        elif l == 'ar':
                            subject = 'كتابك المجاني هنا – احصل على نسختك الآن!'
                            html_message = render_to_string('padlevap/ar.html', data)
                        elif l == 'de':
                            subject = 'Ihr kostenloses Buch ist da – Holen Sie sich jetzt Ihr Exemplar!'
                            html_message = render_to_string('padlevap/de.html', data)
                        elif l == 'es':
                            subject = 'Tu libro gratis está aquí – ¡Consigue tu copia ahora!'
                            html_message = render_to_string('padlevap/es.html', data)
                        elif l == 'it':
                            subject = 'Il tuo libro gratuito è qui – Scarica la tua copia ora!'
                            html_message = render_to_string('padlevap/it.html', data)
                        elif l == 'nl':
                            subject = 'Je gratis boek is hier – Download nu je exemplaar!'
                            html_message = render_to_string('padlevap/nl.html', data)
                        elif l == 'pt':
                            subject = 'Seu Livro Grátis Está Aqui – Baixe Sua Cópia Agora!'
                            html_message = render_to_string('padlevap/pt.html', data)
                        elif l == 'ru':
                            subject = 'Ваша бесплатная книга здесь – получите свою копию прямо сейчас!'
                            html_message = render_to_string('padlevap/ru.html', data)
                        else:
                            subject = 'Din gratis bok är här – hämta din kopia nu!'
                            html_message = render_to_string('padlevap/sv.html', data)

                        # Send the email
                        plain_message = html_message
                        from_email = 'Padlev <contact@padlev.com>'
                        to = em

                        send_mail(subject, plain_message, from_email, [to], html_message=html_message)

                        # Schedule the second email after a one-minute delay
                        #send_second_email.apply_async(args=[data, l], countdown=60000)  # 60 seconds delay

                        return Response(serializer.data)
                    else:
                        return Response(serializer.errors, status=400)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = EmailSerializer(snippets, many=True)
                    return Response(serializer.data)





@api_view(['POST'])
@permission_classes([AllowAny])  # Allow Cron-Job.org to access
def trigger_emails(request):
    # Security: Verify API Key
    if request.headers.get('X-API-KEY') != 'h!6u@q1w%z$9&l^e*0x+3v#b8s$k@r!m2n(c)p=f$g@u^d&wz':
        return Response({"error": "Unauthorized"}, status=401)
    
    clients = ScheduledEmail.objects.filter(is_completed=False)
    emails_processed = 0

    for client in clients:
        now = timezone.now()
        elapsed = (now - client.created_at).total_seconds()

        if client.is_completed:
            continue

        sent_any_email = False

        if not client.welcome_sent and elapsed >= 86400:
            send_email1(client.email, client.language, client.name)
            client.welcome_sent = True
            sent_any_email = True
        elif not client.day1_sent and elapsed >= 172800:
            send_email2(client.email, client.language, client.name)
            client.day1_sent = True
            sent_any_email = True
        elif not client.day2_sent and elapsed >= 259200:
            send_email3(client.email, client.language, client.name)
            client.day2_sent = True
            sent_any_email = True
        elif not client.day3_sent and elapsed >= 345600:
            send_email4(client.email, client.language, client.name)
            client.day3_sent = True
            client.is_completed = True
            sent_any_email = True

        if sent_any_email:
            client.save()
            emails_processed += 1

    return Response({"status": "success", "emails_processed": emails_processed})












from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model
import secrets
import string

User = get_user_model()

def generate_random_password(length=12):
    """Generate a secure random password"""
    alphabet = string.ascii_letters + string.digits + string.punctuation
    password = ''.join(secrets.choice(alphabet) for i in range(length))
    return password

@api_view(['POST'])
@permission_classes([AllowAny])
def email_login_or_register(request):
    """
    Login if email exists, otherwise create new user with random password
    """
    email = request.data.get('email')
    
    if not email:
        return Response(
            {'error': 'Email is required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Normalize email
    email = email.lower().strip()
    
    try:
        # Check if user exists
        user = User.objects.get(email=email)
        
        # User exists - login
        if not user.is_active:
            return Response(
                {'error': 'This account is inactive'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Generate JWT tokens
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': {
                'id': user.id,
                'email': user.email,
                'name': user.full_name,
                'full_name': user.full_name,
                'is_superuser': user.is_superuser,
                'is_staff': user.is_staff,
                'address_line_1': user.address_line_1,
                'address_line_2': user.address_line_2,
                'city': user.city,
                'state': user.state,
                'postalCode': user.postalCode,
                'countryCode': user.countryCode,
                'phoneNumber': user.phoneNumber,
                'status': user.status,
            }
        }, status=status.HTTP_200_OK)
        
    except User.DoesNotExist:
        # User doesn't exist - create new user
        random_password = generate_random_password()
        
        user = User.objects.create_user(
            email=email,
            password=random_password,
            full_name=request.data.get('full_name', ''),
            address_line_1=request.data.get('address_line_1', ''),
            address_line_2=request.data.get('address_line_2', ''),
            city=request.data.get('city', ''),
            state=request.data.get('state', ''),
            postalCode=request.data.get('postalCode', ''),
            countryCode=request.data.get('countryCode', ''),
            phoneNumber=request.data.get('phoneNumber', ''),
            status=request.data.get('status', 'active'),
        )
        
        # Generate JWT tokens
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': {
                'id': user.id,
                'email': user.email,
                'name': user.full_name,
                'full_name': user.full_name,
                'is_superuser': user.is_superuser,
                'is_staff': user.is_staff,
                'address_line_1': user.address_line_1,
                'address_line_2': user.address_line_2,
                'city': user.city,
                'state': user.state,
                'postalCode': user.postalCode,
                'countryCode': user.countryCode,
                'phoneNumber': user.phoneNumber,
                'status': user.status,
            },
            'message': 'New account created successfully'
        }, status=status.HTTP_201_CREATED)




# pages



class PagesGlobal(mixins.ListModelMixin,
                  mixins.CreateModelMixin,
                  generics.GenericAPIView):
                authentication_classes = [TokenAuthentication]
                permission_classes = [IsAuthenticated]
                queryset = Pages.objects.all()
                serializer_class = PagesSerializer
                filter_backends = [SearchFilter]
                search_fields = ['name']

                def post(self, request, *args, **kwargs):
                    return self.create(request, *args, **kwargs)

                def get(self, request, format=None):
                    snippets = self.filter_queryset(self.get_queryset()).order_by('-id')
                    serializer = PagesSerializer(snippets, many=True)
                    return Response(serializer.data)



class Pagesid(APIView):
    """
    Retrieve, update or delete a snippet instance.
    """
    def get_object(self, pk):
        try:
            return Pages.objects.get(pk=pk)
        except Pages.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = PagesSerializer(snippet)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        snippet = self.get_object(pk)
        serializer = PagesSerializer(snippet, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
  
    def delete(self, request, pk, format=None):
        snippet = self.get_object(pk)
        snippet.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)



class BannerView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
 
    def get_permissions(self):
        # GET is public, everything else is staff only
        return [] if self.request.method in SAFE_METHODS else [IsAdminUser()]
 
    def find(self, slot):
        if slot not in dict(Banner.SLOTS):
            raise Http404
        return Banner.objects.filter(slot=slot).first()
 
    def payload(self, banner):
        return {
            "can_edit": self.request.user.is_staff,
            "file": banner.file.url if banner else None,
            "link": banner.link if banner else "",
        }
 
    def save(self, slot, banner):
        old_file = banner.file.name if banner else None
        s = BannerSerializer(banner, data=self.request.data, partial=bool(banner))
        s.is_valid(raise_exception=True)
        if not banner and "file" not in s.validated_data:
            raise serializers.ValidationError({"file": ["Choose a file."]})
        saved = s.save(slot=slot)
        if old_file and old_file != saved.file.name:
            saved.file.storage.delete(old_file)  # remove the replaced file
        return saved
 
    def get(self, request, slot):
        return Response(self.payload(self.find(slot)))
 
    def post(self, request, slot):  # create, or replace what is there
        banner = self.find(slot)
        status = 200 if banner else 201
        return Response(self.payload(self.save(slot, banner)), status=status)
 
    def patch(self, request, slot):  # update an existing banner only
        banner = self.find(slot)
        if not banner:
            raise Http404
        return Response(self.payload(self.save(slot, banner)))
 
    def delete(self, request, slot):
        banner = self.find(slot)
        if not banner:
            raise Http404
        banner.file.delete(save=False)
        banner.delete()
        return Response(status=204)







PAGE_NAMES = ["privacy-policy", "terms-and-conditions", "cookies", "about-us"]
 
class PageContentView(APIView):
    authentication_classes = [TokenAuthentication]
 
    def get_permissions(self):
        return [] if self.request.method in SAFE_METHODS else [IsAdminUser()]
 
    def find(self, name):
        if name not in PAGE_NAMES:
            raise Http404
        return Pages.objects.filter(name=name).first() or Pages(name=name)
 
    def get(self, request, name):
        return Response(PageContentSerializer(self.find(name)).data)
 
    def put(self, request, name):  # creates the page on first save
        s = PageContentSerializer(self.find(name), data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)




SOCIAL_NAMES = ["facebook", "twitter", "instagram", "linkedin", "youtube", "tiktok", "pinterest", "reddit", "snapchat", "whatsapp", "telegram", "discord", "medium", "quora", "tumblr", "vimeo", "flickr", "vk", "wechat", "line", "kakao", "skype", "slack", "github", "gitlab", "bitbucket", "linkedIn", "xing", "meetup", "dribbble", "behance", "deviantart", "soundcloud", "bandcamp", "mixcloud", "anchor", "podbean", "stitcher", "overcast", "castbox", "playerfm", "podchaser", "podtail", "podyssey", "podcastaddict", "pocketcasts", "radioPublic", "spotify-podcast", "apple-podcast"]
 
class SocialContentView(APIView):
    authentication_classes = [TokenAuthentication]
 
    def get_permissions(self):
        return [] if self.request.method in SAFE_METHODS else [IsAdminUser()]
 
    def find(self, name):
        if name not in SOCIAL_NAMES:
            raise Http404
        return Social.objects.filter(name=name).first() or Social(name=name)
 
    def get(self, request, name):
        return Response(SocialSerializer(self.find(name)).data)
 
    def put(self, request, name):  # creates the page on first save
        s = SocialSerializer(self.find(name), data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)