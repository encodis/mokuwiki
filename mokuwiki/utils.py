"""_summary_
"""
import argparse
import collections
import logging
import re

from string import Template

DEFAULT_IMAGE_TYPE = 'jpg'
MARKDOWN_PARA_SEP = "\n\n"


class MetadataReplace(Template):
    """Subclass of Template to allow for different template character.
    """
    delimiter = '?'

    
class OptionsParser:
    # TODO when these error they report they are mokuwiki, not something else!
    def __init__(self) -> None:
        self._parser = argparse.ArgumentParser(exit_on_error=False)
    
    """ See this https://stackoverflow.com/questions/5943249/python-argparse-and-controlling-overriding-the-exit-status-code
    because exit_on_error has bugs
    
    or just do parse_known_args() and ignore errors?
    """
    
    def _update(self, options):
        """Update options based on others
        """
        return options
    
    def parse(self, line) -> dict:
        try:
            options = self._parser.parse_args(re.findall(r"(?:\".*?\"|\S)+", line))
        except (argparse.ArgumentError, argparse.ArgumentTypeError):
            logging.error(f"Error parsing directive for {line}")
            # TODO check returned value when used as options.format will not exist etc
            return {}

        # double quotes will have been preserved and must be removed        
        for attr in vars(options):
            if isinstance(getattr(options, attr), str):
                setattr(options, attr, getattr(options, attr).replace('"', '').replace('\\n', '\n'))
        
        options = self._update(options)
        
        return options

class FileIncludeParser(OptionsParser):
    
    def __init__(self) -> None:
        super().__init__()
        self._parser.add_argument('files')
        self._parser.add_argument('--sort', action='store_true', default=True)
        self._parser.add_argument('--sep', default='')
        self._parser.add_argument('--shift', default=0, type=int)
        self._parser.add_argument('--indent', default='')
        self._parser.add_argument('--before', default='\n')
        self._parser.add_argument('--after', default='\n')
        self._parser.add_argument('--header', default='')
        self._parser.add_argument('--format', default='')
        self._parser.add_argument('--repeat', default=1, type=int)
        
        logging.debug("FileIncludeParser initialized")


class ImageIncludeParser(OptionsParser):
    
    def __init__(self) -> None:
        super().__init__()
        self._parser.add_argument('image', nargs='+')
        self._parser.add_argument('--ext', default=DEFAULT_IMAGE_TYPE)
        self._parser.add_argument('--link', default='')
        self._parser.add_argument('--style', default='')
        self._parser.add_argument('--media', default='')
        self._parser.add_argument('--method', default='')
        self._parser.add_argument('--figure', action='store_true', default=True)
        
        logging.debug("ImageIncludeParser initialized")


class TagListParser(OptionsParser):
    
    def __init__(self) -> None:
        super().__init__()
        self._parser.add_argument('tags', nargs='+')
        self._parser.add_argument('--sort', action='store_true', default=True)
        self._parser.add_argument('--sep', default='')
        self._parser.add_argument('--format', default='')
        self._parser.add_argument('--header', default='')
        self._parser.add_argument('--before', default='\n')
        self._parser.add_argument('--after', default='\n')
        self._parser.add_argument('--table', default='')
        
        """TODO --table option eg. --table "<Name:title,Rank:level"
        so would have column_title:metadata_element, then maybe some 
        way of indicating justification and relative width (so start with
        "<" for left, ">" for right and nothing for centered). Plus something
        for making the column wide, e.g. number of + signs after (each one adds len(name) in spaces)
        
        so --table would set --header, --format and --after accordingly
        
        would do this here? or in parse and have super().parse()
        
        """
        
        logging.debug("TagListParser initialized")

    def _update(self, options):
        """Table definition, will override format and header options
        
        Name1:metadata1;Name2:metadata2
        
        which is column name and metadata element used to populate
        
        <Name = Left justify, i.e. :----
        >Name = Right justify, i.e. ---:
        otherwise centered (:---:)
        
        number of dashes = len(name) - 1 or 2
        
        Name+ = double number of dashes.
        Name++ = triple etc
        
        """
        if not options.table:
            return options

        # breakpoint()
        
        header1 = "|"
        header2 = "|"
        format = "|"
        
        for column_def in options.table.split(';'):
            col_name, _, col_meta = column_def.partition(':')

            width = col_name.count('+') + 1
            width = width * len(col_name)
            
            if col_name.startswith("<"):
                header2 = f"{header2} :{'-'*width} |"
            elif col_name.startswith(">"):
                header2 = f"{header2} {'-'*width}: |"
            else:
                header2 = f"{header2} :{'-'*width}: |"

            header1 = f"{header1} {col_name.strip('<>+')} |"
            format = f"{format} ?{{{col_meta}}} | "
        
        setattr(options, "format", format)
        setattr(options, "header", f"{header1}\n{header2}")
        setattr(options, "after", "")
        
        return options


def make_file_name(name: str, ext: str = '') -> str:
    """Return a valid filename from a string, optionally including a file
    extension. For what 'valid' means in this context, see
    https://stackoverflow.com/questions/295135/turn-a-string-into-a-valid-filename
    
    The equivalent transform on the command line using the `rename` utility can
     be achieved using:
     
        rename -T utf8 -c -d \' -d , -z *.md
    
    Args:
        name (str): A name (usually a page or image title)
        ext (str): A file extension (without the dot). Default is blank.
    
    Returns:
        str: A valid filename
    """
    # TODO should this apply to tag cleaning as well?    
    invalid = "!@£$%^&*()=+.,:;?><{}[]~'\""
    
    name = str(name).strip().replace(' ', '_')
    
    # Should use a regexp like `name = re.sub(r'[^-\w]', '', name)`
    # but this normalizes Unicode letters for some reason
    
    name = "".join(c for c in name if c not in invalid)
    
    name = re.sub(r'__+', '_', name)
    name = name.strip(' -_')
    name = name.lower()
    
    if ext and not ext.startswith('.'):
        ext = f".{ext}"
        
    return name + ext

def make_markdown_span(span_text: str, css_class: str = '') -> str:
    # CHECK can we have empty css for spans? what to do if blank
    if css_class:
        if css_class.startswith('.'):
            css_class = f"{{{css_class}}}"
        else:
            css_class = f"{{.{css_class}}}"
    
    return f"[{span_text}]{css_class}"

def make_markdown_link(show_name: str, page_name: str = '', ns_path: str = '', root_ns: bool = False, anchor_name: str = '') -> str:

    # TODO if namespace targets could be different then you would need to factor that in here
    if not page_name:
        page_name = make_file_name(show_name)
    else:
        page_name = make_file_name(page_name)
    
    # TODO if anchor already in page_name separate out and add later
    
    if anchor_name:
        anchor_name = f"#{anchor_name}"

    if not ns_path:
        # source and target NS are the same
        return f'[{show_name}]({page_name}.html{anchor_name})'

    if root_ns:
        # if target is root just go up one level
        return f'[{show_name}](../{page_name}.html{anchor_name})'
    
    # otherwise go up and come back down
    return f'[{show_name}](../{ns_path}/{page_name}.html{anchor_name})'

def make_wiki_link(page_name: str, namespace: str = '', show_name: str = ''):
    """Make a wiki link from a title and optional namespace alias"""
    
    if page_name.startswith('[[') and page_name.endswith(']]'):
        return page_name
    
    if namespace:
        page_name = f"{namespace}:{page_name}"
    
    if show_name:
        return f"[[{show_name}|{page_name}]]"
    
    return f"[[{page_name}]]"

def make_image_link(image_name: str, caption_name:str|None = None, image_ext: str = 'jpg', media_dir: str = '', method:str = "slugify") -> str:
    
    # TODO with optional class(es)
    
    # if "A Temple of Q" in image_name:
    #     breakpoint()
    
    
    if method == "slugify":
        # use same method as for creating page file names
        file_name = make_file_name(image_name, image_ext)
    elif method == "escape":
        # use HTTP escaping
        pass
    else:
        # do nothing
        file_name = image_name

    if not caption_name:
        caption_name = image_name
            
    if media_dir:
        return f'![{caption_name}]({media_dir}/{file_name})'

    return f'![{caption_name}]({file_name})'

def flatten_dict(dictionary, parent_key=False, separator='.'):
    """
    Turn a nested dictionary into a flattened dictionary
    :param dictionary: The dictionary to flatten
    :param parent_key: The string to prepend to dictionary's keys
    :param separator: The string used to separate flattened keys
    :return: A flattened dictionary
    
    Source: https://stackoverflow.com/questions/6027558/flatten-nested-dictionaries-compressing-keys
    """

    items = []
    
    for key, value in dictionary.items():
        new_key = str(parent_key) + separator + key if parent_key else key
    
        if isinstance(value, collections.abc.MutableMapping):
            items.extend(flatten_dict(value, new_key, separator).items())
        elif isinstance(value, list):
            for k, v in enumerate(value):
                items.extend(flatten_dict({str(k): v}, new_key).items())
        else:
            items.append((new_key, value))
            
    return dict(items)

def param_substitution(content: str, params: dict) -> dict:
    """Use flatten_dict so nested properties are substituted
    """
    params = flatten_dict(params)
    
    return MetadataReplace(content).safe_substitute(params)