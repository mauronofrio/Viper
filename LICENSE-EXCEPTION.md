# Viper Runtime Library Exception

Version 1.0, 28 December 2026. Copyright (C) 2025-2026 mauronofrio.

Viper is licensed under the GNU Affero General Public License, version 3 ("AGPL"; see `LICENSE`). This document grants
an **additional permission** under section 7 of the AGPL. In short: *programs you make with Viper are yours, under the
terms you choose; Viper itself stays under the AGPL.*

## 1. Definitions

- **Viper** is the translator distributed with this document, in its original form or modified.
- **Runtime Parts** are the parts of Viper that it copies, translates or links into its output: the files in `runtime/`
  and `pylib/`, the tables made by `tables.py`, and any code that Viper's other files write into the output or
  substitute in the modules it translates.
- A **Compiled Program** is the C++ code, object code or executable that results from running Viper on a Python program,
  together with the modules that program imports.

## 2. Permission

You may use, run, copy, modify and convey a Compiled Program, including the Runtime Parts it contains in source or
object form, under terms of your choice. The presence of the Runtime Parts does not cause the Compiled Program, or the
Python source it was made from, to be covered by the AGPL, and gives rise to no obligation under it: neither to provide
source code nor to offer it to users who interact with the program over a network (section 13).

## 3. What stays under the AGPL

This permission does not extend to:

- Viper itself, and works based on it other than Compiled Programs;
- the Runtime Parts when conveyed other than as part of a Compiled Program, for example as a library or as part of
  another translator, compiler or interpreter.

A program that contains Viper itself, or offers its function of translating Python programs, is not relieved of the
AGPL by having been compiled with Viper.

## 4. Works of others

This permission covers only what the copyright holder of Viper can license. A Compiled Program may contain works of
others under their own terms: translated parts of the Python standard library, the packages it imports, and libraries such
as OpenSSL, zlib, bzip2, liblzma and the run-time libraries of the C++ compiler. `python viper.py app.py --licenses FILE`
collects their notices.
