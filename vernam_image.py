from PIL import Image
import secrets


def encrypt_image(input_path, output_path, key_path):
    with Image.open(input_path) as source:
        image = source.convert("RGBA")

    image_data = image.tobytes()

    if not image_data:
        raise ValueError("The selected image has no pixel data.")

    key = secrets.token_bytes(len(image_data))

    encrypted_data = bytes(
        value ^ key[index]
        for index, value in enumerate(image_data)
    )

    encrypted_image = Image.frombytes(
        "RGBA", image.size, encrypted_data
    )

    encrypted_image.save(output_path, format="PNG")

    with open(key_path, "wb") as file:
        file.write(key)

    return {
        "bytes_processed": len(image_data),
        "key_size": len(key)
    }


def decrypt_image(input_path, output_path, key_path):
    with Image.open(input_path) as source:
        image = source.convert("RGBA")

    encrypted_data = image.tobytes()

    with open(key_path, "rb") as file:
        key = file.read()

    if len(encrypted_data) != len(key):
        raise ValueError(
            "The encryption key does not match this image."
        )

    if not encrypted_data:
        raise ValueError("The encrypted image has no pixel data.")

    decrypted_data = bytes(
        value ^ key[index]
        for index, value in enumerate(encrypted_data)
    )

    decrypted_image = Image.frombytes(
        "RGBA", image.size, decrypted_data
    )

    decrypted_image.save(output_path, format="PNG")

    return {
        "bytes_processed": len(encrypted_data)
    }
