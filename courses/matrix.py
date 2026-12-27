from django import forms
from django.db import transaction


class MatrixForm(forms.Form):
    """A table form with one input per (row, column) cell. An empty cell means "no value"."""

    def __init__(self, rows, columns, values, make_field, row_label, column_label, data=None, prefix=None):
        super().__init__(data=data, prefix=prefix)
        self.rows = rows
        self.columns = columns
        self.row_label = row_label
        self.column_labels = [column_label(column) for column in columns]
        for row in rows:
            for column in columns:
                name = f"cell_{row.id}_{column.id}"
                self.fields[name] = make_field()
                self.fields[name].required = False
                self.initial[name] = values.get((row.id, column.id))

    def table(self):
        """Rows for the template: (row label, [cell inputs])."""
        return [
            (self.row_label(row), [self[f"cell_{row.id}_{column.id}"] for column in self.columns])
            for row in self.rows
        ]

    def cleaned_values(self):
        """{(row_id, column_id): value} for every cell the page sent; None means the cell was cleared.

        Cells the page did not show, such as a student enrolled after it was opened,
        are left out, so saving never touches them.
        """
        values = {}
        for row in self.rows:
            for column in self.columns:
                name = f"cell_{row.id}_{column.id}"
                if self.add_prefix(name) in self.data:
                    values[(row.id, column.id)] = self.cleaned_data.get(name)
        return values


def cell_values(queryset, row_field, column_field, value_field):
    """Read stored objects into {(row_id, column_id): value} for the table."""
    return {
        (getattr(obj, row_field + "_id"), getattr(obj, column_field + "_id")): getattr(obj, value_field)
        for obj in queryset
    }


def save_cells(queryset, row_field, column_field, value_field, values):
    """Make the stored objects match the table: create, update or delete."""
    model = queryset.model
    existing = {
        (getattr(obj, row_field + "_id"), getattr(obj, column_field + "_id")): obj
        for obj in queryset
    }
    to_delete = []
    to_create = []
    to_update = []
    for (row_id, column_id), value in values.items():
        obj = existing.get((row_id, column_id))
        if value is None:
            if obj is not None:
                to_delete.append(obj.pk)
        elif obj is None:
            to_create.append(model(**{row_field + "_id": row_id, column_field + "_id": column_id, value_field: value}))
        elif getattr(obj, value_field) != value:
            setattr(obj, value_field, value)
            to_update.append(obj)

    # At most three queries, however big the table is.
    with transaction.atomic():
        if to_delete:
            model.objects.filter(pk__in=to_delete).delete()
        if to_create:
            model.objects.bulk_create(to_create)
        if to_update:
            model.objects.bulk_update(to_update, [value_field])