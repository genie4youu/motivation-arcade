"""기계 색과 테마의 색표. make_frames.py 가 읽는다. 이름은 arcade_core.py 의 LOOKS 에 있다.

색은 완성된 그림에 나오는 그대로 적는다.
  body   몸통: 밝은 모서리, 앞면, 그늘, 짙은 그늘, 테두리
  glass  유리통 안쪽 벽: 뒤, 옆, 모서리 선
  panel  조작판: 밝은 모서리, 윗면, 앞면
  inner  출구 안: 바닥, 옆, 뒤
  sign   간판 바탕, word 간판 글자, screen 전광판 바탕, lamp 전광판 글자, line 말풍선 테두리
  specks 유리통 벽에 흩뿌리는 작은 무늬: (모양, 색들)
"""

SKY = "b2e1fd 8ec9f4 7bb7e9"


def look(body, panel, glass=SKY, inner=None, sign="fef9eb", word=None, screen="4c319b", lamp="ffe07a", line=None, specks=None):
    edge, _, shade, deep, outline = body.split()
    return {"body": body.split(), "glass": glass.split(), "panel": panel.split(),
            "inner": (inner or f"{shade} {deep} {outline}").split(), "sign": sign.split(), "screen": screen.split(),
            "word": word or line or deep, "lamp": lamp, "line": line or deep, "specks": specks}


LOOKS = {
    # 단색
    "purple": look("e5d3ff bf9dfe a57df4 8d67de 5227a1", "e1fded b8f5da 91e3c3", inner="cc91e4 924ba6 854195",
                   line="6a3fb5"),
    "pink": look("ffe6f1 ffb3d4 f893bd e673a6 94305f", "fffbe4 ffedab f0cf82", inner="ef9cc4 bb5587 a3446f",
                 screen="8e2f5e", line="cf4a88"),
    "sky": look("e2f4ff a2d6ff 7cbcf7 5a9de3 1f4c8e", "fff2f8 ffd2e4 f2acca", inner="86bdf0 4b7fc2 3f6cab",
                glass="d8f3f4 b6e4ea 9bd2dc", screen="244f92", line="2f74c0"),
    "mint": look("e4fff4 a2f0d5 79dab9 55bb99 1b6655", "fffaea ffe5c0 f2c698", inner="86d8bb 3f9a80 34826c",
                 screen="1d5f55", line="1f8f78"),
    # 테마
    "christmas": look("ffc9c2 ee5a5e d23f49 ad2a3a 5e0f20", "d2f5d6 6fcb8d 45a56d", glass="7d9ce0 6583cc 5270b6",
                      inner="d4717a 8f2233 78192a", screen="17513a", lamp="ffec9c", line="b82a3c",
                      specks=("snow", "ffffff eaf2ff")),
    "seollal": look("c8d4ff 6583e0 4a67c8 354da4 182358", "ffd0c4 f2706a d04c4f", glass="fff3cf ffe6ae f6d08c",
                    inner="8ea4ea 3b4f9c 2f4186", screen="8a1f33", lamp="ffe89a", line="2f479e",
                    specks=("petal", "ff9aa2 ffffff 8fd0a0")),
    "cyber": look("ff62cf 43348a 33276f 271d57 100a2c", "c4ffff 45e6ee 1fb4cc", glass="33226e 281a58 1ce0f0",
                  inner="5b48a8 2b1f5e 1f1648", sign="1c133f", word="54f5ff", screen="140d30", lamp="ff7ad9",
                  line="5a3fc0", specks=("rain", "45e6ee ff62cf 8f7bff")),
    "antique": look("f0c896 b97c4c 9c633a 7b4a2a 3d2010", "fff2c0 e6bd62 c2933f", glass="efe6c8 dfd2aa c4b282",
                    inner="b98a5c 6b4226 59351d", sign="fbf2d8", screen="352016", lamp="ffd98a", line="7c4e28",
                    specks=("dot", "d9c48c f8f0d6")),
    "vintage": look("fffdf0 fbeccb ecd2a0 cfae78 66472f", "ffdcb4 f8a066 de7c46", glass="b4e6dc 93d4c9 75bdb3",
                    inner="e0bd88 a0743f 8a6234", screen="2f5f5f", lamp="ffeec0", line="bf5f30",
                    specks=("dot", "d4f4ee 7cc6bb")),
    "blossom": look("ffffff ffe8f0 fccfdd f0adc4 9c4468", "f0fde2 c6eca0 9cd077", glass="d4eeff b6dffc 9ccdf2",
                    inner="f5b8cc c26d8d ab5877", screen="9c3f68", lamp="fff3c4", line="d75c90",
                    specks=("petal", "ffb3cd ffd6e4 ffffff")),
    "ocean": look("ccf7ff 5cc6ee 38a4de 227fc0 0b3a6e", "fffae0 ffe6a8 efc67c", glass="84e2ea 60cadc 44b0cc",
                  inner="6cc0e6 1f6ca4 195a8c", screen="0f4a7c", lamp="fff0a8", line="1a76b0",
                  specks=("bubble", "c8f8fa ffffff")),
    "halloween": look("ffe0a8 ffa348 f08628 cc661a 552410", "dfc2ff a276de 7f54ba", glass="6f529e 5d4288 483170",
                      inner="d08a4e 7a3c1c 643016", screen="2e1846", lamp="ffc063", line="7d42a8",
                      specks=("star", "ffe07a ffc063")),
    "space": look("eef2ff b9c6ea 98a8d4 7585b8 262c60", "dcd4ff 9a8af6 7464d6", glass="30327c 262766 191a4c",
                  inner="8c9cd0 44508c 384278", screen="12143c", lamp="9df2ff", line="4248a4",
                  specks=("star", "ffffff fff0a0 a8d8ff")),
    "forest": look("dcf7c2 92d878 72bc5e 549a48 1f4a26", "fde2bc dca468 b88048", glass="dcf8e0 c2efcc a4dcb4",
                   inner="8ac272 3f7a3a 336830", screen="2c4a22", lamp="f6ffb0", line="43873c",
                   specks=("petal", "a4dc8c 84c878 f0fff0")),
    "candy": look("ffe6f6 ff96cc f573b4 d94f98 80195a", "dcfffa 8ff0e6 64d2ca", glass="fffce0 fff5bc fbe794",
                  inner="f7a0cc b04484 983870", screen="84205e", lamp="fff3a0", line="d9488f",
                  specks=("sprinkle", "ff8fc4 7fe0f0 b89cff ffc94f")),
    "cloud": look("ffffff ebf2ff d2dffa aebfea 5a70b0", "fff2fc f8d6ee e6b4dc", glass="d8e8ff c6dafd b0c8f6",
                  inner="b8c8f0 7488c4 6477b2", screen="4c62a8", lamp="fff3c0", line="6c84ce",
                  specks=("puff", "ffffff eef5ff")),
}
