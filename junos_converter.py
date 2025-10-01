#!/usr/bin/env python3

#
# Copyright (c) 2017 carles.kishimoto@gmail.com
#
# Licensed under the Apache License, Version 2.0 (the "License"); you may not
# use this file except in compliance with the License.  You may obtain a copy
# of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
# WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.  See the
# License for the specific language governing permissions and limitations under
# the License.

import argparse
import sys


def print_set_command(lcommands, leaf, output_file=None):
    output = "%s %s" % (" ".join(lcommands), leaf)
    if output_file:
        print(output, file=output_file)
    else:
        print(output)


def print_annotation(annotation_target, annotation_text, output_file=None):
    # Clean up the annotation text - remove /* and */ and extra whitespace
    clean_text = annotation_text.strip()
    if clean_text.startswith('/*'):
        clean_text = clean_text[2:].strip()
    if clean_text.endswith('*/'):
        clean_text = clean_text[:-2].strip()

    # Replace multiple whitespace/newlines with \n for proper formatting
    import re
    clean_text = re.sub(r'\s*\*\s*', ' ', clean_text)  # Remove * line prefixes
    clean_text = re.sub(r'\s+', ' ', clean_text)       # Normalize whitespace
    clean_text = clean_text.strip()

    output = 'annotate %s "%s"' % (annotation_target, clean_text)
    if output_file:
        print(output, file=output_file)
    else:
        print(output)


def replace_curly(s):
    return s.replace("{", "{\n").replace("}", "\n}")


def get_set_config(input_source, ignore_annotations, output_file=None):
    try:
        if input_source == sys.stdin:
            data = input_source.read()
        else:
            with open(input_source, "r") as f:
                data = f.read()
    except IOError:
        print("Error: Could not read input file:", input_source, file=sys.stderr)
        sys.exit(1)

    # Add \n for one-line configs
    if not '"' in data:
        data = replace_curly(data)
    else:
        # Do not replace curly brackets if within double quotes
        # curly brackets can show up in as-path expressions
        # Assume an even number of double quotes
        data = '"'.join(
            [
                item if i % 2 != 0 else replace_curly(item)
                for i, item in enumerate(data.split('"'))
            ]
        )

    # Keep pending annotation for the next element
    pending_annotation = ""
    lres = ["set"]

    for elem in data.split("\n"):
        elem = elem.strip()
        if elem == "" or elem.startswith("#"):
            continue

        if elem.startswith("/*"):
            # Start collecting annotation - may span multiple lines
            if elem.endswith("*/"):
                # Single line comment
                pending_annotation = elem
            else:
                # Multi-line comment start
                pending_annotation = elem
        elif pending_annotation and not pending_annotation.endswith("*/"):
            # Continue collecting multi-line comment
            pending_annotation += " " + elem
        else:
            # Process regular configuration element
            clean_elem = elem.strip("\t\n\r{ ")

            # If we have a pending annotation, apply it to this element
            if pending_annotation and not ignore_annotations:
                # Determine the annotation target based on current context
                if len(lres) > 1:
                    # We're inside a configuration block, annotate relative to parent
                    annotation_target = " ".join(lres[1:])  # Skip "set"
                else:
                    # We're at top level, use the element itself
                    if ";" in clean_elem:
                        # It's a leaf, use just the keyword
                        annotation_target = clean_elem.split()[0]
                    else:
                        # It's a container
                        annotation_target = clean_elem

                print_annotation(annotation_target, pending_annotation, output_file)
                pending_annotation = ""

            # Handle inactive elements
            if "inactive" in clean_elem:
                clean_elem = clean_elem.replace("inactive: ", "")
                linactive = list(lres)
                linactive[0] = "deactivate"
                print_set_command(linactive, clean_elem, output_file)

            # Handle protected elements
            if "protect" in clean_elem:
                clean_elem = clean_elem.replace("protect: ", "")
                lprotect = list(lres)
                lprotect[0] = "protect"
                print_set_command(lprotect, clean_elem, output_file)

            # Handle configuration elements
            if ";" in clean_elem:  # this is a leaf
                print_set_command(lres, clean_elem.split(";")[0], output_file)
            elif clean_elem == "}":  # Up one level remove parent
                lres.pop()
            else:
                lres.append(clean_elem)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=">>> Juniper display set")
    parser.add_argument(
        "--ignore-annotations",
        required=False,
        default=False,
        action="store_true",
        help="Specify if annotations should be removed from the output",
    )
    parser.add_argument(
        "--input",
        required=False,
        type=str,
        help="Specify the input Junos configuration file (if not provided, reads from STDIN)",
    )
    parser.add_argument(
        "--output",
        "-o",
        required=False,
        type=str,
        help="Specify the output file (if not provided, writes to STDOUT)",
    )

    args = parser.parse_args()

    # Determine input source
    if args.input:
        input_source = args.input
    else:
        input_source = sys.stdin

    # Determine output destination
    output_file = None
    if args.output:
        try:
            output_file = open(args.output, 'w')
        except IOError:
            print("Error: Could not open output file:", args.output, file=sys.stderr)
            sys.exit(1)

    try:
        get_set_config(input_source, args.ignore_annotations, output_file)
    finally:
        if output_file:
            output_file.close()
