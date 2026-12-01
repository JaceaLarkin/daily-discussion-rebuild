from django import forms

from .models import Classroom, Discussion


class ClassroomCreateForm(forms.ModelForm):
    class Meta:
        model = Classroom
        fields = ["name"]
        widgets = {"name": forms.TextInput(attrs={"maxlength": 120, "placeholder": "e.g. Programming 10A"})}


class JoinClassForm(forms.Form):
    join_code = forms.CharField(
        max_length=10,
        label="Class join code",
        widget=forms.TextInput(attrs={"autocomplete": "off", "placeholder": "Enter the code from your teacher"}),
    )

    def clean_join_code(self):
        return self.cleaned_data["join_code"].strip().upper()


class DiscussionCreateForm(forms.ModelForm):
    class_mode = forms.ChoiceField(
        label="Save as",
        choices=(("draft", "Draft"), ("scheduled", "Scheduled")),
        widget=forms.RadioSelect,
    )
    classrooms = forms.ModelMultipleChoiceField(
        queryset=Classroom.objects.none(), required=False,
        widget=forms.CheckboxSelectMultiple, label="Assign to classes",
    )
    discussion_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    visible_at = forms.DateTimeField(required=False, widget=forms.DateTimeInput(attrs={"type": "datetime-local"}))
    submissions_open_at = forms.DateTimeField(required=False, widget=forms.DateTimeInput(attrs={"type": "datetime-local"}))
    submissions_close_at = forms.DateTimeField(required=False, widget=forms.DateTimeInput(attrs={"type": "datetime-local"}))
    late_policy = forms.ChoiceField(choices=(
        ("prevent", "Prevent late submissions"),
        ("allow", "Allow late submissions"),
        ("mark", "Allow late submissions but mark them late"),
    ))
    replies_enabled = forms.BooleanField(required=False, initial=True, label="Allow student replies")

    class Meta:
        model = Discussion
        fields = ["title", "content"]
        widgets = {"content": forms.Textarea(attrs={"rows": 6, "placeholder": "Write the discussion prompt"})}

    def __init__(self, *args, teacher, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["classrooms"].queryset = Classroom.objects.filter(owner=teacher, is_active=True)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("class_mode") == "scheduled":
            if not cleaned.get("classrooms"):
                self.add_error("classrooms", "Select at least one active class to schedule this discussion.")
            if not cleaned.get("discussion_date"):
                self.add_error("discussion_date", "A date is required for a scheduled discussion.")

            visible = cleaned.get("visible_at")
            opens = cleaned.get("submissions_open_at")
            closes = cleaned.get("submissions_close_at")
            if visible and opens and opens < visible:
                self.add_error("submissions_open_at", "Submissions cannot open before the prompt is visible.")
            if opens and closes and closes < opens:
                self.add_error("submissions_close_at", "Submissions cannot close before they open.")
        return cleaned
