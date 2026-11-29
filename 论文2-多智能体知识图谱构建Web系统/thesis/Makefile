# 编译论文：make        清理中间文件：make clean
.PHONY: all clean
all:
	latexmk -xelatex main.tex
	cp main.pdf 毕业论文.pdf
clean:
	latexmk -c main.tex
	rm -f main.bbl main.xdv
