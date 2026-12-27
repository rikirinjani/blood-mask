USE `synthetic`;
CREATE TABLE `t` (`name` varchar(100) COLLATE utf8mb4_bin, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('O\'Example','{"t":"O\\u0027Example","more":"abcdefg');
