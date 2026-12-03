from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("discussion", "0002_alter_discussion_content"),
    ]

    operations = [
        migrations.AlterField(
            model_name="discussionversion",
            name="discussion",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="versions",
                to="discussion.discussion",
            ),
        ),
    ]
