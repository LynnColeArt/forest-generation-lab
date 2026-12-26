"""GTK 4 controller. Only the worker thread talks to Stick Man."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
from gi.repository import Gdk, GLib, Gtk

from forest import Plot
from studio import Planting, preview, session


def render(target, plot, yaw, frame):
    with TemporaryDirectory() as scratch:
        workspace = Path.cwd() if target else scratch
        with session(workspace) as call:
            if plot.continuous is None:
                plot = replace(plot, continuous=bool(plot.relief and call.supports_surfaces()))
            if (plot.wave or plot.align_grass) and not call.surface_motion:
                raise ValueError('Choose a Stick Man build with animated surface support.')
            ops = plot.operations()
            if not ops:
                raise ValueError('Add at least one tree or tuft.')
            planting = Planting(ops)
            path = target or 'draft.stick.json'
            if not target:
                call('model_new', path=path)
            with planting.batch(call, workspace) as batch:
                png, revision = preview(call, path, batch, yaw, frame,
                                        added_joints=planting.joints)
            return png, (target, revision, planting)


def apply(draft):
    target, revision, planting = draft
    with session(Path.cwd()) as call, planting.batch(call, Path.cwd()) as batch:
        if target:
            call('model_edit', path=target, operations=batch, expected_revision=revision,
                 mutation_id=str(uuid4()))
            return 'Added to the stage. Save in Stick Man to keep the changes.'
        name = f'grove-{uuid4().hex[:8]}.stick.json'
        call('model_new', path=name, operations=batch)
        return f'Saved {Path.cwd() / name}'


def discover():
    with session(Path.cwd()) as call:
        return call('sessions')['models']


class Lab(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='Forest Generation Lab',
                         default_width=1080, default_height=968)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.draft = None
        self.paths = [None]
        layout = Gtk.Box(spacing=18)
        for edge in ('top', 'bottom', 'start', 'end'):
            getattr(layout, 'set_margin_' + edge)(18)
        self.set_child(layout)
        self.panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_child(self.panel)
        layout.append(scroll)
        self.inputs = {}

        def heading(label):
            title = Gtk.Label(label=label, xalign=0)
            title.add_css_class('heading')
            self.panel.append(title)

        def number(key, label, low, high, step, value):
            row = Gtk.Box(spacing=10)
            row.append(Gtk.Label(label=label, hexpand=True, xalign=0))
            spin = Gtk.SpinButton.new_with_range(low, high, step)
            if step < 1:
                spin.set_digits(2)
            spin.set_value(value)
            spin.connect('value-changed', self.changed)
            row.append(spin)
            self.panel.append(row)
            self.inputs[key] = spin

        heading('Canopy')
        self.species = Gtk.DropDown.new_from_strings(['Mixed grove', 'Pine', 'Oak'])
        self.species.connect('notify::selected', self.changed)
        self.panel.append(self.species)
        self.detail = Gtk.DropDown.new_from_strings(
            ['Classic', 'Woodland', 'Close-up', 'Specimen'])
        self.detail.set_selected(1)
        self.detail.connect('notify::selected', self.changed)
        self.panel.append(self.detail)
        number('trees', 'Trees', 0, 16, 1, 4)
        number('height', 'Tree height (m)', 2, 10, .25, 5)
        number('spacing', 'Min. spacing (m)', 0, 8, .25, 3.5)
        self.inputs['spacing'].set_tooltip_text('Minimum trunk distance. Zero restores the original grid.')
        number('relief', 'Relief (m)', 0, 2, .1, 1)
        self.inputs['relief'].set_tooltip_text('Zero leaves the stage floor bare.')
        heading('Ground cover')
        number('grass', 'Grass tufts', 0, 128, 1, 40)
        number('blade', 'Grass height (m)', .1, 1.5, .05, .65)
        self.terrain = Gtk.DropDown.new_from_strings(['Auto terrain', 'Spline surface', 'Mounds'])
        self.terrain.connect('notify::selected', self.changed)
        self.panel.append(self.terrain)
        number('wave', 'Wave (m)', 0, 2, .1, 0)
        self.align = Gtk.CheckButton(label='Align grass to slope')
        self.align.connect('toggled', self.changed)
        self.panel.append(self.align)
        heading('Scene')
        number('seed', 'Seed', 0, 999999, 1, 42)
        number('wind', 'Wind strength', 0, 1, .05, .5)
        number('frame', 'Preview frame', 1, 97, 1, 1)
        number('yaw', 'View angle (°)', -180, 180, 5, 28)
        heading('Destination')
        self.target = Gtk.DropDown.new_from_strings(['New project'])
        self.target.connect('notify::selected', self.changed)
        self.panel.append(self.target)
        scan = Gtk.Button(label='Find shared stages')
        scan.connect('clicked', lambda _: self.job(discover, self.stages))
        self.panel.append(scan)
        self.show_button = Gtk.Button(label='Preview in Stick Man')
        self.show_button.connect('clicked', self.show_draft)
        self.panel.append(self.show_button)
        self.commit = Gtk.Button(label='Save new project', sensitive=False)
        self.commit.add_css_class('suggested-action')
        self.commit.connect('clicked', lambda _: self.job(lambda: apply(self.draft), self.saved))
        self.panel.append(self.commit)
        view = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=True)
        layout.append(view)
        self.image = Gtk.Picture(vexpand=True, can_shrink=True)
        view.append(self.image)
        self.status = Gtk.Label(wrap=True, max_width_chars=70, selectable=True)
        view.append(self.status)
        self.show_draft()

    def changed(self, *_):
        self.draft = None
        self.commit.set_sensitive(False)
        self.commit.set_label('Add to stage' if self.target.get_selected() else 'Save new project')
        self.status.set_text('Preview to review your changes before applying.')

    def stages(self, models):
        self.paths = [None] + [m['path'] for m in models]
        labels = ['New project'] + [m['path'][:24] for m in models]
        self.target.set_model(Gtk.StringList.new(labels))
        self.target.set_selected(0)
        self.changed()
        self.status.set_text(f'{len(models)} shared stages found. Choose a destination and preview.')

    def job(self, work, done):
        self.panel.set_sensitive(False)
        self.status.set_text('Working with Stick Man…')

        def finish(future):
            self.panel.set_sensitive(True)
            try:
                done(future.result())
            except Exception as error:
                self.changed()
                self.status.set_text(str(error))

        self.pool.submit(work).add_done_callback(lambda future: GLib.idle_add(finish, future))

    def show_draft(self, *_):
        values = {k: v.get_value_as_int() if v.get_digits() == 0 else v.get_value()
                  for k, v in self.inputs.items()}
        frame, yaw = values.pop('frame'), values.pop('yaw')
        plot = Plot(species=self.species.get_selected(), detail=self.detail.get_selected(),
                    align_grass=self.align.get_active(),
                    continuous=(None, True, False)[self.terrain.get_selected()], **values)
        target = self.paths[self.target.get_selected()]
        self.job(lambda: render(target, plot, yaw, frame), self.ready)

    def ready(self, result):
        png, self.draft = result
        self.image.set_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(png)))
        self.commit.set_sensitive(True)
        planting = self.draft[2]
        self.status.set_text(f'Proposed planting   ·   {planting.groups} groups   ·   '
                             f'{planting.joints:,} / 4,096 joints')

    def saved(self, message):
        self.changed()
        self.status.set_text(message)


if __name__ == '__main__':
    app = Gtk.Application(application_id='org.forestlab.Editor')
    app.connect('activate', lambda app: Lab(app).present())
    app.run()
