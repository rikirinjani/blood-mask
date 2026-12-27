USE `synthetic`;
CREATE TABLE `o` (`id` int, `a` varchar(40), `b` varbinary(40));
INSERT INTO `o` VALUES (1,'it''s','x\'),(9,\'y'),(2,'a\\','b\\\\'),(3,'',NULL),(4,'NULL','\0\Z\n\t\r\"\b');
INSERT INTO `o` (`b`,`id`,`a`) VALUES (_binary 'q;\n-- z',5,'/* no */'),(0x00FF27,6,'\%\_\q'),(X'4142',7,'é');
/*!40101 SET SQL_MODE='NO_BACKSLASH_ESCAPES' */;
INSERT INTO `o` VALUES (8,'a\','it''s\');
