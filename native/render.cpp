#include <QCoreApplication>
#include <QImageReader>
#include <QImageWriter>
#include <cstdio>
#include "bcgfilter.h"
#include "wbfilter.h"
#include "cbfilter.h"

using namespace Digikam;

template<typename Filter, typename Settings>
static DImg applyFilter(DImg& image, const Settings& settings)
{
    Filter filter(&image, nullptr, settings);
    filter.startFilterDirectly();
    return filter.getTargetImage();
}

int main(int argc, char** argv)
{
    QCoreApplication app(argc, argv);
    if (argc != 12)
    {
        fprintf(stderr, "Expected input output edge EV temperature saturation brightness contrast red green blue\n");
        return 2;
    }
    QImageReader reader(QString::fromLocal8Bit(argv[1]));
    reader.setAutoTransform(true);
    QImage source = reader.read();
    if (source.isNull())
    {
        fprintf(stderr, "%s\n", qPrintable(reader.errorString()));
        return 1;
    }
    DImg image(source.convertToFormat(QImage::Format_ARGB32));
    const int edge = QByteArray(argv[3]).toInt();
    WBContainer wb;
    wb.expositionMain = QByteArray(argv[4]).toDouble();
    wb.temperature = QByteArray(argv[5]).toDouble();
    wb.saturation = QByteArray(argv[6]).toDouble();
    if (!wb.isDefault())
        image = applyFilter<WBFilter>(image, wb);

    BCGContainer bcg;
    bcg.brightness = QByteArray(argv[7]).toDouble();
    bcg.contrast = QByteArray(argv[8]).toDouble();
    if (!bcg.isDefault())
        image = applyFilter<BCGFilter>(image, bcg);

    CBContainer balance;
    balance.red = QByteArray(argv[9]).toDouble();
    balance.green = QByteArray(argv[10]).toDouble();
    balance.blue = QByteArray(argv[11]).toDouble();
    if (balance.red != 1 || balance.green != 1 || balance.blue != 1)
        image = applyFilter<CBFilter>(image, balance);

    if (edge > 0 && qMax(image.width(), image.height()) > edge)
        image = image.smoothScale(edge, edge, Qt::KeepAspectRatio);

    QImageWriter writer(QString::fromLocal8Bit(argv[2]), "png");
    if (image.isNull() || !writer.write(image.copyQImage()))
    {
        fprintf(stderr, "%s\n", qPrintable(writer.errorString()));
        return 1;
    }
    return 0;
}
