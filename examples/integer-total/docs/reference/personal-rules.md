# Personal rules

Personal rules are your own list of values that must never reach a
repository. Examples are your name, e-mail address, user name, host
names and phone number. The privacy check searches every file for
them. You build the list with `make privacy-init`. This page explains
the steps. For how the scan works inside, see
[scanner-details.md](scanner-details.md).

## Before you start

- Work in a private place. The helper shows what you type and the
  local values it offers. Do not use it during a screen share or a
  recording.
- Use a real terminal. Pipes and redirected output are refused.
- Keep the rules file outside every repository. Set
  `PROJECT_PRIVACY_FILE` to its absolute path first. Never commit the
  path or the contents.
- Run it yourself. Agents never run it and never see your values.

## Step by step

1. Run `make privacy-init`.
2. A notice appears. Press Enter to go on, or Ctrl-C to stop.
3. The menu depends on the file. With no file or a blank file you can
   add values now, go without, or quit. With rules you can keep them
   and add more, start new, or quit.
4. The helper asks whether to offer local values on screen. These
   are your Git name and e-mail address, login name, home path and
   host name. Answer `y` or `n`. For each offer, `y` takes it.
5. You are asked for each category in turn: full name, user name,
   e-mail address, home path, host and device names, phone number,
   employer or client names, and other values.
6. Type one value and press Enter. You are asked for another. An empty
   answer ends that category.
7. You see the proposed total and are asked to confirm. Nothing is
   written before you answer `y`.
8. The helper prints "Saved personal rules by category:" and the
   count for each category. It never prints the values. The file has
   mode 0600. A newly created final rules folder uses mode 0700 or
   stricter. Existing folders keep their permissions; intermediate parents
   are created with the usual permissions under your umask.

## Running it again

Choose one of these when rules exist:

- Keep: your rules stay and the new values are added. Duplicates are
  kept once.
- Start new: the old rules are replaced, but only after the final
  confirmation. The question shows how many rules are replaced.
- Quit: the file is left unchanged.

## Going without

You may save a blank file. The scan then does not check your name,
e-mail address, user name, host names or similar values. Passwords,
tokens and addresses of your own systems are still checked. If a
personal value ends up in a pushed public repository, it cannot be
taken back. You can add values at any time by running the helper again.

## If you stop it or it is interrupted

- Ctrl-C before saving: nothing changes. The old file stays as it was.
- Ctrl-C while saving: the signal is held until the save has finished.
  The file is then the complete new file. You see the summary. It is
  never a mix of old and new.
- A crash or power cut while saving: the file is either the old one or
  the complete new one. The helper may leave a temporary file named
  `.personal-rules-` followed by random letters in the rules folder.
  At the start of the next run, before the interview, the helper removes
  leftovers with the exact temporary-name shape in that folder only, never
  the rules file itself. It removes only regular files that
  you own, and never follows links. It prints one line with the count
  and never shows names or contents.
- After saving, the helper also syncs the folder to the disk. If that
  cannot be confirmed, it says so.

To see what is saved, run `make privacy-init` again and choose quit.
The menu shows counts for each category only.

## Test it yourself

Use made-up values and a throwaway copy. Never type real values.

1. Make a new empty folder with `mktemp -d` and copy the project into
   it.
2. In that copy, set `PROJECT_PRIVACY_FILE` to a new path in another
   new `mktemp -d` folder, for example `/tmp/example-rules/rules.toml`.
3. Run `make privacy-init`. Answer `n` to the local offers. Enter a
   value such as `Example Person`, then finish each category with an
   empty answer.
4. Press Ctrl-C at any prompt to see that nothing is written.
5. Run it again and choose quit to see the counts.
6. Delete both folders when you are done.
