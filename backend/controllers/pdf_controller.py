from services.pdf_processor import (
    add_page_numbers,
    compress,
    convert_images_to_pdf,
    convert_pdf_to_images,
    convert_pdf_to_word,
    extract_all_pages,
    extract_selected_pages,
    merge, merge_by_size,
    pdf_info,
    protect_password,
    remove_pages,
    remove_password,
    repair_pdf,
    reorder_pages,
    split_by_size,
    split_custom,
    split_fixed,
    validate_pdf
)

class PDFController:
    def merge(self, pdf_paths, output_path):
        return merge(pdf_paths, output_path)
    
    def merge_by_size(self, source_dir, dest_dir, max_size_mb, recursive=False, sort_by='name', prefix=''):
        return merge_by_size(source_dir, dest_dir, max_size_mb, recursive, sort_by, prefix)
    
    def split_custom(self, pdf_path, output_dir, intervals_str, combine=False, part_prefix="part", combine_name="combined"):
        return split_custom(pdf_path, output_dir, intervals_str, combine, part_prefix, combine_name)

    def split_fixed(self, pdf_path, output_dir, pages_per_file, combine=False, part_prefix="part", combine_name="combined"):
        return split_fixed(pdf_path, output_dir, pages_per_file, combine, part_prefix, combine_name)
    
    def split_by_size(self, pdf_path, output_dir, max_size_mb, prefix=''):
        return split_by_size(pdf_path, output_dir, max_size_mb, prefix)

    def extract_all_pages(self, pdf_path, output_dir, prefix=''):
        return extract_all_pages(pdf_path, output_dir, prefix)
    
    def extract_selected_pages(self, pdf_path, output_dir, pages_selection, prefix='', combine=False, combine_name=None):
        return extract_selected_pages(pdf_path, output_dir, pages_selection, prefix, combine, combine_name)

    def remove_pages(self, pdf_path, output_path, pages_to_remove_str, save_removed=False, removed_output_path=None):
        return remove_pages(pdf_path, output_path, pages_to_remove_str, save_removed, removed_output_path)

    def reorder_pages(self, pdf_path, output_path, new_order_str):
        return reorder_pages(pdf_path, output_path, new_order_str)

    def add_page_numbers(self, input_path, output_path, start_page=1, end_page=None,
                        start_number=1, color='#000000', background_color=None,
                        position='bottom-center', font_size=12, show_background=False,
                        margin_cm=1.0):
        return add_page_numbers(input_path, output_path, start_page, end_page, start_number,
                                color, background_color, position, font_size, show_background,
                                margin_cm)

    def convert_to_word(self, pdf_path, output_path, pages_selection='all'):
        return convert_pdf_to_word(pdf_path, output_path, pages_selection)

    def convert_images_to_pdf(self, image_paths, output_path, combine=True, margin_cm=0.5,
                            orientation='portrait', resize_mode='cover', naming='prefix',
                            prefix='image'):
        return convert_images_to_pdf(
            image_paths, output_path, combine, margin_cm,
            orientation, resize_mode, naming, prefix
        )

    def convert_pdf_to_images(self, pdf_paths, output_dir, pages_selection='all', image_format='png', prefix=''):
        return convert_pdf_to_images(pdf_paths, output_dir, pages_selection, image_format, prefix)

    def compress(self, input_path, output_path, compression_level='medium',
                    jpeg_quality=90, remove_metadata=False,
                    downscale_images=False):
        return compress(input_path, output_path, compression_level, jpeg_quality, remove_metadata, downscale_images)

    def validate(self, pdf_path):
        return validate_pdf(pdf_path)

    def info(self, pdf_path):
        return pdf_info(pdf_path)

    def repair(self, input_path, output_path):
        return repair_pdf(input_path, output_path)

    def protect_password(self, input_path, output_path, password):
        return protect_password(input_path, output_path, password)

    def remove_password(self, input_path, output_path, password):
        return remove_password(input_path, output_path, password)

    # --- OCR (item10): import lazy para isolar a dependência do
    # pytesseract — se faltar, so a feature de OCR falha, nao todo o
    # controller de PDF. ---
    def ocr_text(self, pdf_path, language='por+eng', dpi=300, pages=None):
        from services.pdf_ocr import extrair_texto
        return extrair_texto(pdf_path, language=language, dpi=dpi,
                             pages=pages)

    def ocr_searchable(self, input_path, output_path, language='por+eng',
                       dpi=300, pages=None):
        from services.pdf_ocr import tornar_pesquisavel
        return tornar_pesquisavel(input_path, output_path,
                                  language=language, dpi=dpi, pages=pages)