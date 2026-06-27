from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User,Book,BookPhoto

class CustomUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = UserCreationForm.Meta.fields + ('email', 'fullname', 'age', 'country', 'city')

class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True
    
class BookForm(forms.ModelForm):
    """Форма добавления/редактирования книги"""
    
    # Дополнительные фото (несколько)
    # additional_photos = forms.ImageField(
    #     widget=MultipleFileInput(attrs={'multiple': True}),
    #     required=False,
    #     label='Дополнительные фото состояния'
    # )
    
    class Meta:
        model = Book
        fields = [
            'title', 'author', 'description', 'isbn',
            'year_published', 'publisher', 'pages',
            'category', 
            #'tags', 
            'cover_image', 'book_file',
            'condition', 'condition_description',
            'transfer_type', 'transfer_terms', 'price',
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'bt-input',
                'placeholder': 'Название книги'
            }),
            'author': forms.TextInput(attrs={
                'class': 'bt-input',
                'placeholder': 'Автор'
            }),
            'description': forms.Textarea(attrs={
                'class': 'bt-textarea',
                'rows': 4,
                'placeholder': 'Описание книги'
            }),
            'isbn': forms.TextInput(attrs={
                'class': 'bt-input',
                'placeholder': 'ISBN (опционально)'
            }),
            'year_published': forms.NumberInput(attrs={
                'class': 'bt-input',
                'placeholder': 'Год издания'
            }),
            'publisher': forms.TextInput(attrs={
                'class': 'bt-input',
                'placeholder': 'Издательство'
            }),
            'pages': forms.NumberInput(attrs={
                'class': 'bt-input',
                'placeholder': 'Количество страниц'
            }),
            'category': forms.Select(attrs={
                'class': 'bt-select'
            }),
            # 'tags': forms.TextInput(attrs={
            #     'class': 'bt-input',
            #     'placeholder': 'Теги через запятую'
            # }),
            'cover_image': forms.FileInput(attrs={
                'class': 'bt-file-input',
                'accept': 'image/*'
            }),
            'book_file': forms.FileInput(attrs={
                'class': 'bt-file-input',
                'accept': '.txt,.html,.htm,.pdf,.epub,.fb2,.fb2.zip,text/plain,text/html,application/pdf,application/epub+zip,application/xml,text/xml,application/zip'
            }),
            'condition': forms.Select(attrs={
                'class': 'bt-select'
            }),
            'condition_description': forms.Textarea(attrs={
                'class': 'bt-textarea',
                'rows': 3,
                'placeholder': 'Подробное описание состояния книги'
            }),
            'transfer_type': forms.Select(attrs={
                'class': 'bt-select'
            }),
            'transfer_terms': forms.Textarea(attrs={
                'class': 'bt-textarea',
                'rows': 3,
                'placeholder': 'Условия передачи книги'
            }),
            'price': forms.NumberInput(attrs={
                'class': 'bt-input',
                'placeholder': 'Цена (если применимо)'
            }),
        }
        labels = {
            'title': 'Название',
            'author': 'Автор',
            'description': 'Описание',
            'isbn': 'ISBN',
            'year_published': 'Год издания',
            'publisher': 'Издательство',
            'pages': 'Страниц',
            'category': 'Категория',
            #'tags': 'Теги',
            'cover_image': 'Обложка книги',
            'book_file': 'Файл книги',
            'condition': 'Состояние',
            'condition_description': 'Описание состояния',
            'transfer_type': 'Тип передачи',
            'transfer_terms': 'Условия передачи',
            'price': 'Цена',
        }



class BookPhotoForm(forms.ModelForm):
    """Форма для отдельной загрузки фото"""
    class Meta:
        model = BookPhoto
        fields = ['image', 'caption', 'is_condition_photo']
        widgets = {
            'image': forms.FileInput(attrs={'class': 'bt-file-input'}),
            'caption': forms.TextInput(attrs={
                'class': 'bt-input',
                'placeholder': 'Подпись к фото'
            }),
            'is_condition_photo': forms.CheckboxInput(attrs={'class': 'bt-checkbox'}),
        }

class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['fullname', 'age', 'country', 'city', 'phone_number', 'about_me', 'email']
        widgets = {
            'fullname': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Введите ваше полное имя'
            }),
            'age': forms.NumberInput(attrs={
                'class': 'form-input',
                'placeholder': 'Ваш возраст',
                'min': '1',
                'max': '120'
            }),
            'country': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Страна проживания'
            }),
            'city': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Город'
            }),
            'phone_number': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': '+996 XXX XX XX XX'
            }),
            'about_me': forms.Textarea(attrs={
                'class': 'form-textarea',
                'placeholder': 'Расскажите о себе...',
                'rows': '4',
                'maxlength': '500'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-input',
                'placeholder': 'your@email.com'
            }),
        }
