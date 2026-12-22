"""A made-up lesson as an automatic captioner delivers it: lower case, no punctuation, rolling lines."""

SPOKEN = """
so in this video we're going to look at virtual environments in python and why you need one |
um if you've ever installed a package and it broke another project then you already know the problem |
a virtual environment is an isolated folder that holds its own python interpreter and its own packages |
so every project gets its own set of dependencies and they never clash with each other |
to create one you run python dash m venv and then the name of the folder which is usually called dot venv |
once it's created you have to activate it and on linux you source the activate script inside the bin folder |
on windows the script lives in the scripts folder instead so keep that in mind |
you can tell that it's active because the name of the environment shows up in front of your prompt |
now let's talk about pip |
pip is the package installer for python and it downloads packages from the python package index |
when you run pip install requests it goes into the active environment and nowhere else |
never install packages into the system interpreter because the operating system depends on it |
for example on ubuntu a lot of the desktop tools are written in python and you can break them |
next let's talk about the requirements file |
a requirements file is a plain text list of the packages your project needs with their versions |
you create it with pip freeze and you send the output into a file called requirements dot txt |
always pin the versions in production because a new release can change the behaviour of your application |
let's say a colleague clones your project they create a virtual environment and run pip install with the file |
and now they have exactly the same packages as you so it works on both machines |
also make sure you add the virtual environment folder to your git ignore file |
because it is large and it only works on the machine where it was created |
so to recap create one environment per project install with pip and pin your versions |
thanks for watching and don't forget to subscribe
"""


def rolling_vtt() -> str:
    """Two-line rolling captions: each cue repeats the line before it, as on YouTube."""
    out, t, previous = ["WEBVTT\n"], 1.0, ""
    for thought in SPOKEN.split("|"):
        words = thought.split()
        for i in range(0, len(words), 7):
            line = " ".join(words[i : i + 7])
            length = 0.36 * len(line.split())
            out.append(f"{_stamp(t)} --> {_stamp(t + length)}\n{previous}\n{line}\n")
            previous, t = line, t + length
        t += 1.1
    return "\n".join(out)


def _stamp(t: float) -> str:
    return f"{int(t // 3600):02d}:{int(t // 60 % 60):02d}:{t % 60:06.3f}"
