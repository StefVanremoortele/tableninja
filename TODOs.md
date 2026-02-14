# Bugs
- Border sometimes stays when window is already moved to another location. This happens for example when a window is focused and then gets moved because of tiling function. When a window is moved it should recalculate the border position. A system needs to be developed that functions as a controller and remembers position history of tables
- GUI centerization bug when not starting fullscreen
- window maximization happens on the wrong monitor (main) and does not return back to the same position and size when un-mazimizing.
- after maximization the window should be triggered to focus again, because now it is losing focus (or at least it does not have the active border)

# Features
 - remove blue color from 'highlight color' configuration in Appearance tabview
 - make input fields have the same width stretch
 - the monitor/grid preview screen should fill the container
 - project refactoring/restructuring for scalability